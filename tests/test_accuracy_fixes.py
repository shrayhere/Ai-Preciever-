import io
import json
import os
import struct
import sys
import urllib.error
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import app as app_module
import database.db as db_module
from config import Config
from detectors.ai_detector import AIDetector
from detectors.forensics_detector import ForensicsDetector
from detectors.metadata_detector import MetadataDetector
from routes import main_routes
from scoring.scorer import AuthenticityScorer


def _make_image_bytes(fmt: str = "JPEG", size=(240, 240), color=(110, 140, 170), quality=90) -> bytes:
    img = Image.new("RGB", size, color=color)
    if size[0] > 60 and size[1] > 60:
        draw = ImageDraw.Draw(img)
        draw.rectangle([30, 30, size[0] - 30, size[1] - 30], fill=(190, 90, 60))
    buf = io.BytesIO()
    save_kwargs = {"format": fmt}
    if fmt == "JPEG":
        save_kwargs["quality"] = quality
    img.save(buf, **save_kwargs)
    return buf.getvalue()


@pytest.fixture
def isolated_env(tmp_path, monkeypatch):
    """Uses a temporary SQLite DB and upload folder for each test."""
    db_file = str(tmp_path / "test_deepverify.db")
    upload_dir = str(tmp_path / "uploads")
    os.makedirs(upload_dir, exist_ok=True)

    monkeypatch.setattr(db_module, "get_db_path", lambda: db_file)
    monkeypatch.setattr(Config, "UPLOAD_FOLDER", upload_dir)
    db_module.init_db()

    flask_app = app_module.create_app()
    flask_app.config["TESTING"] = True
    return flask_app, upload_dir


# ---------------------------------------------------------------------------
# 1. Filename Invariance Tests
# ---------------------------------------------------------------------------

def test_filename_invariance_detectors_and_scorer(tmp_path):
    raw_bytes = _make_image_bytes("JPEG", size=(256, 256))
    path_camera = tmp_path / "IMG_2042.jpg"
    path_ai_name = tmp_path / "chatgpt_photo_midjourney_dalle.jpg"
    path_camera.write_bytes(raw_bytes)
    path_ai_name.write_bytes(raw_bytes)

    meta_det = MetadataDetector()
    forensic_det = ForensicsDetector()
    scorer = AuthenticityScorer()

    meta_a = meta_det.analyze(str(path_camera))
    meta_b = meta_det.analyze(str(path_ai_name))
    assert meta_a == meta_b
    assert meta_a["metadata_score"] == 0.0
    assert not any("AI generator" in f for f in meta_a["flags"])

    heatmap_dir = str(tmp_path / "heatmaps")
    for_a = forensic_det.analyze(str(path_camera), output_heatmap_dir=heatmap_dir)
    for_b = forensic_det.analyze(str(path_ai_name), output_heatmap_dir=heatmap_dir)

    assert for_a["forensic_score"] == for_b["forensic_score"]
    assert for_a["ela_score"] == for_b["ela_score"]
    assert for_a["fft_score"] == for_b["fft_score"]
    assert for_a["noise_consistency_score"] == for_b["noise_consistency_score"]
    # Heatmap filenames must use a random id, never the uploaded filename
    assert "IMG_2042" not in for_a["heatmap_path"]
    assert "chatgpt" not in for_b["heatmap_path"]
    assert for_a["heatmap_path"] != for_b["heatmap_path"]

    ai_stub = {"available": True, "ai_score": 0.12, "label": "Real"}
    res_a = scorer.evaluate(ai_stub, for_a, meta_a)
    res_b = scorer.evaluate(ai_stub, for_b, meta_b)
    assert res_a["category"] == res_b["category"]
    assert res_a["confidence_score"] == res_b["confidence_score"]
    assert res_a["sub_scores"] == res_b["sub_scores"]
    assert res_a["signals_agreed"] == res_b["signals_agreed"]


def test_filename_invariance_route(isolated_env, monkeypatch):
    flask_app, _ = isolated_env
    monkeypatch.setattr(
        main_routes.ai_detector,
        "analyze",
        lambda _p: {"available": True, "ai_score": 0.15, "label": "Real", "status": "success"},
    )
    raw_bytes = _make_image_bytes("JPEG", size=(220, 220))
    client = flask_app.test_client()

    r1 = client.post("/analyze", data={"image": (io.BytesIO(raw_bytes), "IMG_2042.jpg")}, content_type="multipart/form-data")
    r2 = client.post("/analyze", data={"image": (io.BytesIO(raw_bytes), "chatgpt_photo.jpg")}, content_type="multipart/form-data")
    assert r1.status_code == 200
    assert r2.status_code == 200

    hist = client.get("/history").get_json()["scans"]
    assert len(hist) == 2
    assert hist[0]["category"] == hist[1]["category"]
    assert hist[0]["final_score"] == hist[1]["final_score"]
    assert hist[0]["ai_score"] == hist[1]["ai_score"]
    assert hist[0]["forensic_score"] == hist[1]["forensic_score"]


# ---------------------------------------------------------------------------
# 2. Upload Validation & Privacy Cleanup Tests
# ---------------------------------------------------------------------------

def test_upload_validation_rejects_fake_extension_and_invalid_types(isolated_env):
    flask_app, _ = isolated_env
    client = flask_app.test_client()

    # Plain text masquerading as .jpg
    res_txt = client.post(
        "/analyze",
        data={"image": (io.BytesIO(b"not an image at all"), "fake.jpg")},
        content_type="multipart/form-data",
    )
    assert res_txt.status_code == 400
    assert res_txt.get_json()["success"] is False

    # GIF masquerading as .png
    gif_buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(10, 20, 30)).save(gif_buf, format="GIF")
    res_gif = client.post(
        "/analyze",
        data={"image": (io.BytesIO(gif_buf.getvalue()), "anim.png")},
        content_type="multipart/form-data",
    )
    assert res_gif.status_code == 400


def test_upload_validation_rejects_oversized_bytes_and_dimensions(isolated_env):
    flask_app, _ = isolated_env
    client = flask_app.test_client()

    # > 8 MB payload
    oversized = b"\xff\xd8\xff" + (b"\x00" * (8 * 1024 * 1024 + 1024))
    res_big = client.post(
        "/analyze",
        data={"image": (io.BytesIO(oversized), "huge.jpg")},
        content_type="multipart/form-data",
    )
    assert res_big.status_code in (400, 413)

    # > 6000 px on one side (6001 x 16 PNG compresses small in bytes, tests dimension limit)
    wide_png = _make_image_bytes("PNG", size=(6001, 16))
    res_dim = client.post(
        "/analyze",
        data={"image": (io.BytesIO(wide_png), "wide.png")},
        content_type="multipart/form-data",
    )
    assert res_dim.status_code == 400
    assert "6000" in res_dim.get_json()["error"]


def test_upload_accepts_jpg_png_webp_and_deletes_original(isolated_env, monkeypatch):
    flask_app, upload_dir = isolated_env
    monkeypatch.setattr(
        main_routes.ai_detector,
        "analyze",
        lambda _p: {"available": True, "ai_score": 0.1, "label": "Real", "status": "success"},
    )
    client = flask_app.test_client()

    for ext, fmt in [("jpg", "JPEG"), ("png", "PNG"), ("webp", "WEBP")]:
        raw = _make_image_bytes(fmt, size=(128, 128))
        res = client.post(
            "/analyze",
            data={"image": (io.BytesIO(raw), f"sample_origin.{ext}")},
            content_type="multipart/form-data",
        )
        assert res.status_code == 200, res.get_json()

    # Only generated heatmap_*.png files should remain on disk; no original uploads or dv_tmp_*
    files_on_disk = os.listdir(upload_dir)
    assert len(files_on_disk) == 3
    assert all(f.startswith("heatmap_") and f.endswith(".png") for f in files_on_disk)

    # Original upload URL must not serve user uploads
    assert client.get("/uploads/sample_origin.jpg").status_code == 404
    # Heatmap URL must work
    assert client.get(f"/uploads/{files_on_disk[0]}").status_code == 200


# ---------------------------------------------------------------------------
# 3. Scorer Thresholds & Confidence Capping Tests (Synthetic Inputs)
# ---------------------------------------------------------------------------

def test_scorer_whatsapp_compressed_real_not_flagged_as_ai():
    scorer = AuthenticityScorer()
    # Borderline ViT score (above old 0.50 threshold) from heavy JPEG compression, clean FFT & moderate ELA, no EXIF
    ai_res = {"available": True, "ai_score": 0.52}
    forensic_res = {
        "forensic_score": 0.27,
        "ela_score": 0.42,
        "fft_score": 0.18,
        "noise_consistency_score": 0.25,
        "heatmap_path": "heatmap_123.png",
    }
    meta_res = {"metadata_score": 0.0, "flags": ["EXIF camera metadata absent (common for web exports)"]}

    out = scorer.evaluate(ai_res, forensic_res, meta_res)
    assert out["category"] == AuthenticityScorer.CATEGORY_AUTHENTIC
    # Single-signal / neutral AI stance caps confidence
    assert out["confidence_score"] <= AuthenticityScorer.CAP_SINGLE_SIGNAL


def test_scorer_strong_ai_with_corroboration_and_signal_agreement():
    scorer = AuthenticityScorer()
    ai_res = {"available": True, "ai_score": 0.93}
    forensic_res = {
        "forensic_score": 0.44,
        "ela_score": 0.35,
        "fft_score": 0.54,
        "noise_consistency_score": 0.32,
        "heatmap_path": "heatmap_abc.png",
    }
    meta_res = {"metadata_score": 0.0, "flags": []}

    out = scorer.evaluate(ai_res, forensic_res, meta_res)
    assert out["category"] == AuthenticityScorer.CATEGORY_AI_GENERATED
    assert "AI Model" in out["signals_agreed"]
    assert "Forensic Analysis" in out["signals_agreed"]
    assert out["confidence_score"] > 80.0


def test_scorer_manipulated_threshold():
    scorer = AuthenticityScorer()
    ai_res = {"available": True, "ai_score": 0.15}
    forensic_res = {
        "forensic_score": 0.50,
        "ela_score": 0.58,
        "fft_score": 0.20,
        "noise_consistency_score": 0.48,
        "heatmap_path": "heatmap_edit.png",
    }
    meta_res = {
        "metadata_score": 0.6,
        "software": "Adobe Photoshop",
        "flags": ["Editing software signature detected: photoshop"],
    }

    out = scorer.evaluate(ai_res, forensic_res, meta_res)
    assert out["category"] == AuthenticityScorer.CATEGORY_MANIPULATED
    assert "Forensic Analysis" in out["signals_agreed"]
    assert "Metadata / Content Credentials" in out["signals_agreed"]


def test_scorer_disagreement_caps_confidence():
    scorer = AuthenticityScorer()
    ai_res = {"available": True, "ai_score": 0.88}
    forensic_res = {
        "forensic_score": 0.12,
        "ela_score": 0.10,
        "fft_score": 0.08,
        "noise_consistency_score": 0.12,
        "heatmap_path": "heatmap_dis.png",
    }
    meta_res = {
        "metadata_score": 0.0,
        "camera_make": "Canon",
        "camera_model": "EOS R5",
        "flags": ["Camera metadata verified: Canon EOS R5"],
    }

    out = scorer.evaluate(ai_res, forensic_res, meta_res)
    assert out["confidence_score"] <= AuthenticityScorer.CAP_DISAGREEMENT
    assert out["signals_disagreed"]


def test_content_credentials_c2pa_detection(tmp_path):
    # Create a JPEG containing an APP11 (0xFFEB) JUMBF/C2PA payload identifying ChatGPT
    base_jpeg = _make_image_bytes("JPEG", size=(100, 100))
    payload = b"jumb\x00\x00c2pa.claim\x00claim_generator: ChatGPT / OpenAI\x00trainedAlgorithmicMedia"
    app11_seg = b"\xff\xeb" + struct.pack(">H", len(payload) + 2) + payload
    c2pa_jpeg = base_jpeg[:2] + app11_seg + base_jpeg[2:]

    p = tmp_path / "photo.jpg"
    p.write_bytes(c2pa_jpeg)

    meta_res = MetadataDetector().analyze(str(p))
    assert meta_res["content_credentials"]["present"] is True
    assert meta_res["content_credentials"]["generator"] == "ChatGPT"
    assert meta_res["content_credentials"]["is_ai"] is True
    assert any("Content Credentials found: ChatGPT" in flag for flag in meta_res["flags"])


# ---------------------------------------------------------------------------
# 4. "AI Model Skipped" Path Tests
# ---------------------------------------------------------------------------

def test_ai_detector_serverless_missing_or_failing_hf_space_returns_unavailable(tmp_path, monkeypatch):
    img_path = tmp_path / "img.jpg"
    img_path.write_bytes(_make_image_bytes("JPEG", size=(100, 100)))

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("HF_SPACE_URL", raising=False)
    det = AIDetector()
    res_no_url = det.analyze(str(img_path))
    assert res_no_url["available"] is False
    assert res_no_url["ai_score"] is None

    # Failing / timing-out HF_SPACE_URL must NOT fake a score
    monkeypatch.setenv("HF_SPACE_URL", "https://example-broken-space.invalid")
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(urllib.error.URLError("timed out")),
    )
    res_err = det.analyze(str(img_path))
    assert res_err["available"] is False
    assert res_err["ai_score"] is None


def test_ai_detector_serverless_hf_space_success(tmp_path, monkeypatch):
    img_path = tmp_path / "img.jpg"
    img_path.write_bytes(_make_image_bytes("JPEG", size=(100, 100)))

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("HF_SPACE_URL", "https://user-deepverify.hf.space")

    class FakeResp:
        status = 200

        def read(self):
            return json.dumps({"label": "artificial", "score": 0.91}).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr("urllib.request.urlopen", lambda *_args, **_kwargs: FakeResp())
    det = AIDetector()
    res = det.analyze(str(img_path))
    assert res["available"] is True
    assert res["ai_score"] == 0.91
    assert res["label"] == "AI"


def test_ai_skipped_scorer_and_results_page(isolated_env, monkeypatch):
    flask_app, _ = isolated_env
    monkeypatch.setattr(
        main_routes.ai_detector,
        "analyze",
        lambda _p: {"available": False, "ai_score": None, "label": None, "status": "skipped"},
    )

    client = flask_app.test_client()
    raw = _make_image_bytes("JPEG", size=(160, 160))
    post_res = client.post(
        "/analyze",
        data={"image": (io.BytesIO(raw), "IMG_2041.jpg")},
        content_type="multipart/form-data",
    )
    assert post_res.status_code == 200
    scan_id = post_res.get_json()["scan_id"]

    # Full original filename including prefix before underscore must be preserved
    home_html = client.get("/").get_data(as_text=True)
    assert "IMG_2041.jpg" in home_html
    assert "deepfake" not in home_html.lower()

    page = client.get(f"/results/{scan_id}")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "IMG_2041.jpg" in html
    assert "No editing signs found" in html
    assert "Likely Authentic" not in html
    assert "Can't confirm whether it's AI-generated without the AI model." in html
    assert html.count("AI model check skipped. Verdict is based on forensic checks only.") == 1
    assert "Tested on 82 images: 59.8% accuracy. Treat results as a hint, not proof." in html
    assert "deepfake" not in html.lower()

    # Confidence must be capped when AI model is skipped
    hist = client.get("/history").get_json()["scans"]
    assert hist[0]["category"] == AuthenticityScorer.CATEGORY_NO_EDITING_SIGNS
    assert hist[0]["final_score"] <= AuthenticityScorer.CAP_AI_SKIPPED
    assert hist[0]["upload_time_iso"].endswith("Z")


def test_ai_skipped_strong_forensics_keeps_likely_manipulated():
    scorer = AuthenticityScorer()
    out = scorer.evaluate(
        {"available": False, "ai_score": None},
        {"forensic_score": 0.52, "ela_score": 0.56, "fft_score": 0.12, "noise_consistency_score": 0.45},
        {"metadata_score": 0.0, "flags": []},
    )
    assert out["category"] == AuthenticityScorer.CATEGORY_MANIPULATED
    assert out["category"] == "Likely Manipulated"
    assert "AI model check skipped" not in out["explanation"]


def test_sample_images_exist_and_produce_expected_verdicts():
    from detectors.forensics_detector import ForensicsDetector
    import tempfile

    samples_dir = os.path.join(ROOT_DIR, "static", "samples")
    for fname in ("phone_photo.jpg", "edited_photo.jpg", "ai_image.jpg"):
        assert os.path.isfile(os.path.join(samples_dir, fname))

    meta_det = MetadataDetector()
    for_det = ForensicsDetector()
    scorer = AuthenticityScorer()
    ai_skipped = {"available": False, "ai_score": None}

    with tempfile.TemporaryDirectory() as td:
        phone_out = scorer.evaluate(
            ai_skipped,
            for_det.analyze(os.path.join(samples_dir, "phone_photo.jpg"), output_heatmap_dir=td),
            meta_det.analyze(os.path.join(samples_dir, "phone_photo.jpg")),
        )
        edited_out = scorer.evaluate(
            ai_skipped,
            for_det.analyze(os.path.join(samples_dir, "edited_photo.jpg"), output_heatmap_dir=td),
            meta_det.analyze(os.path.join(samples_dir, "edited_photo.jpg")),
        )
        ai_out = scorer.evaluate(
            ai_skipped,
            for_det.analyze(os.path.join(samples_dir, "ai_image.jpg"), output_heatmap_dir=td),
            meta_det.analyze(os.path.join(samples_dir, "ai_image.jpg")),
        )

    assert phone_out["category"] == "No editing signs found"
    assert edited_out["category"] == "Likely Manipulated"
    assert ai_out["category"] == "Likely AI-Generated"


# ---------------------------------------------------------------------------
# 5. Per-Session History Isolation Tests
# ---------------------------------------------------------------------------

def test_per_session_history_isolation(isolated_env, monkeypatch):
    flask_app, upload_dir = isolated_env
    monkeypatch.setattr(
        main_routes.ai_detector,
        "analyze",
        lambda _p: {"available": True, "ai_score": 0.12, "label": "Real", "status": "success"},
    )

    client_a = flask_app.test_client()
    client_b = flask_app.test_client()

    raw_a = _make_image_bytes("JPEG", size=(140, 140), color=(50, 80, 110))
    raw_b = _make_image_bytes("PNG", size=(140, 140), color=(110, 80, 50))

    res_a = client_a.post("/analyze", data={"image": (io.BytesIO(raw_a), "alpha.jpg")}, content_type="multipart/form-data")
    res_b = client_b.post("/analyze", data={"image": (io.BytesIO(raw_b), "beta.png")}, content_type="multipart/form-data")
    assert res_a.status_code == 200
    assert res_b.status_code == 200

    scan_a = res_a.get_json()["scan_id"]
    scan_b = res_b.get_json()["scan_id"]

    hist_a = client_a.get("/history").get_json()["scans"]
    hist_b = client_b.get("/history").get_json()["scans"]
    assert [s["id"] for s in hist_a] == [scan_a]
    assert [s["id"] for s in hist_b] == [scan_b]

    # Browser B cannot view Browser A's scan report
    cross_res = client_b.get(f"/results/{scan_a}")
    assert cross_res.status_code == 302

    # Browser A clearing its history must NOT delete Browser B's history or heatmap
    clear_a = client_a.post("/clear_history", headers={"X-Requested-With": "XMLHttpRequest"})
    assert clear_a.status_code == 200
    assert client_a.get("/history").get_json()["scans"] == []

    hist_b_after = client_b.get("/history").get_json()["scans"]
    assert [s["id"] for s in hist_b_after] == [scan_b]
    heatmap_b = hist_b_after[0]["heatmap_path"]
    assert os.path.isfile(os.path.join(upload_dir, heatmap_b))
