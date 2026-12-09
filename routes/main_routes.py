import os
import tempfile
import uuid
from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.utils import secure_filename
from PIL import Image

from config import Config
from detectors.ai_detector import AIDetector
from detectors.forensics_detector import ForensicsDetector
from detectors.metadata_detector import MetadataDetector
from scoring.scorer import AuthenticityScorer
from database.models import ScanRecord

main_bp = Blueprint("main", __name__)

# Initialize detectors (lazy load inside detectors)
ai_detector = AIDetector()
forensics_detector = ForensicsDetector()
metadata_detector = MetadataDetector()
scorer = AuthenticityScorer()


def get_or_create_session_id() -> str:
    sid = session.get("sid")
    if not sid:
        sid = uuid.uuid4().hex
        session["sid"] = sid
        session.permanent = True
    return sid


def _detect_magic_format(header: bytes):
    if header.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "WEBP"
    return None


def validate_image_file(file):
    """
    Validates uploaded image by real file type (magic bytes + Pillow decode),
    size (<= 8 MB), and dimensions (<= 6000 px per side), not by filename extension.
    """
    if not file or not file.filename:
        return False, "No file selected."

    try:
        file.stream.seek(0, os.SEEK_END)
        file_size = file.stream.tell()
        file.stream.seek(0)
    except Exception:
        return False, "Could not read uploaded file stream."

    if file_size == 0:
        return False, "Uploaded file is empty."

    if file_size > Config.MAX_CONTENT_LENGTH:
        return False, "File size exceeds 8 MB limit."

    header = file.stream.read(16)
    file.stream.seek(0)
    magic_format = _detect_magic_format(header)
    if magic_format not in Config.ALLOWED_FORMATS:
        return False, "Invalid file type. Only real JPG, PNG, and WebP images are allowed."

    try:
        img = Image.open(file.stream)
        actual_format = (img.format or "").upper()
        if actual_format not in Config.ALLOWED_FORMATS or actual_format != magic_format:
            return False, f"Unsupported or mismatched image format: {actual_format or 'unknown'}."

        width, height = img.size
        if (
            width <= 0
            or height <= 0
            or width > Config.MAX_IMAGE_DIMENSION
            or height > Config.MAX_IMAGE_DIMENSION
        ):
            return (
                False,
                f"Image dimensions ({width}x{height}) exceed {Config.MAX_IMAGE_DIMENSION} px per side limit.",
            )

        img.verify()
        file.stream.seek(0)
        img_check = Image.open(file.stream)
        img_check.load()
        file.stream.seek(0)
    except Image.DecompressionBombError:
        return False, f"Image dimensions exceed {Config.MAX_IMAGE_DIMENSION} px per side limit."
    except Exception as e:
        return False, f"File verification failed: {str(e)}"

    return True, magic_format.lower()


@main_bp.app_errorhandler(413)
def handle_file_too_large(_err):
    return jsonify({"success": False, "error": "File size exceeds 8 MB limit."}), 413


@main_bp.route("/")
def index():
    sid = get_or_create_session_id()
    recent_scans = ScanRecord.get_recent(limit=7, session_id=sid)
    return render_template("index.html", recent_scans=recent_scans)


@main_bp.route("/analyze", methods=["POST"])
def analyze():
    if "image" not in request.files:
        return jsonify({"success": False, "error": "No image file provided."}), 400

    file = request.files["image"]
    is_valid, err_or_fmt = validate_image_file(file)
    if not is_valid:
        return jsonify({"success": False, "error": err_or_fmt}), 400

    sid = get_or_create_session_id()
    display_name = secure_filename(file.filename) or f"image.{err_or_fmt}"

    try:
        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    except Exception:
        pass

    # Save upload to a temporary file with a random name; delete it immediately after analysis
    tmp_fd, temp_upload_path = tempfile.mkstemp(
        prefix="dv_tmp_", suffix=f".{err_or_fmt}", dir=Config.UPLOAD_FOLDER
    )
    os.close(tmp_fd)

    try:
        file.save(temp_upload_path)

        ai_res = ai_detector.analyze(temp_upload_path)
        forensic_res = forensics_detector.analyze(temp_upload_path, output_heatmap_dir=Config.UPLOAD_FOLDER)
        metadata_res = metadata_detector.analyze(temp_upload_path)

        final_res = scorer.evaluate(ai_res, forensic_res, metadata_res)

        scan_id = ScanRecord.create(
            filename=display_name,
            ai_score=final_res["sub_scores"]["ai_score"],
            forensic_score=final_res["sub_scores"]["forensic_score"],
            metadata_flags=final_res["metadata_flags"],
            final_score=final_res["confidence_score"],
            category=final_res["category"],
            explanation=final_res["explanation"],
            heatmap_path=final_res["heatmap_path"],
            session_id=sid,
            ai_available=final_res["ai_available"],
            signals_agreed=final_res["signals_agreed"],
            c2pa_generator=final_res["c2pa_generator"],
            sub_scores=final_res["sub_scores"],
        )

        return jsonify({
            "success": True,
            "scan_id": scan_id,
            "redirect_url": url_for("main.results", scan_id=scan_id),
        })

    except Exception as e:
        current_app.logger.error(f"Error during analysis: {e}")
        return jsonify({"success": False, "error": f"Analysis failed: {str(e)}"}), 500
    finally:
        # Always delete the original uploaded image immediately after analysis
        if os.path.exists(temp_upload_path):
            try:
                os.remove(temp_upload_path)
            except Exception as cleanup_err:
                current_app.logger.warning(f"Failed to remove temporary upload {temp_upload_path}: {cleanup_err}")


@main_bp.route("/results/<int:scan_id>")
def results(scan_id):
    sid = get_or_create_session_id()
    scan = ScanRecord.get_by_id(scan_id, session_id=sid)
    if not scan:
        flash("Scan record not found for this browser session.", "error")
        return redirect(url_for("main.index"))

    return render_template("results.html", scan=scan)


@main_bp.route("/history")
def history():
    sid = get_or_create_session_id()
    recent_scans = ScanRecord.get_recent(limit=7, session_id=sid)
    return jsonify({"success": True, "scans": recent_scans})


@main_bp.route("/clear_history", methods=["POST"])
def clear_history():
    try:
        sid = get_or_create_session_id()
        deleted_records = ScanRecord.delete_all(session_id=sid)

        for rec in deleted_records:
            if rec.get("heatmap_path"):
                heatmap_file = os.path.basename(rec["heatmap_path"])
                heatmap_path = os.path.join(Config.UPLOAD_FOLDER, heatmap_file)
                if os.path.isfile(heatmap_path):
                    try:
                        os.remove(heatmap_path)
                    except Exception as e:
                        current_app.logger.warning(f"Failed to delete heatmap file {heatmap_path}: {e}")

        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({"success": True, "message": "Session audit log history cleared successfully."})

        flash("Your session scan audit log was cleared successfully.", "success")
        return redirect(url_for("main.index"))
    except Exception as e:
        current_app.logger.error(f"Error clearing audit history: {e}")
        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({"success": False, "error": str(e)}), 500
        flash("Failed to clear audit history.", "error")
        return redirect(url_for("main.index"))


@main_bp.route("/uploads/<filename>")
def uploaded_file(filename):
    safe_name = os.path.basename(filename)
    # Only generated forensic heatmaps are retained and served; original uploads are deleted.
    if safe_name != filename or not (safe_name.startswith("heatmap_") and safe_name.endswith(".png")):
        abort(404)

    target_path = os.path.join(Config.UPLOAD_FOLDER, safe_name)
    if os.path.isfile(target_path):
        return send_from_directory(Config.UPLOAD_FOLDER, safe_name)

    abort(404)


@main_bp.route("/favicon.ico")
def favicon():
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="#0f4c81" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="12" cy="12" r="4"/>'
        '</svg>'
    )
    return Response(svg, mimetype="image/svg+xml")
