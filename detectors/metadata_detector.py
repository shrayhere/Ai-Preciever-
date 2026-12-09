import io
import json
import logging
import re
import struct
from typing import Any, Dict, Optional

from PIL import Image, ExifTags
from .base_detector import BaseDetector

logger = logging.getLogger(__name__)

EDITING_SOFTWARE_SIGNATURES = [
    "photoshop", "gimp", "lightroom", "paint.net", "photopea",
    "affinity", "coreldraw", "canva", "pixlr", "snapseed"
]

AI_GENERATOR_SIGNATURES = [
    "chatgpt", "dall-e", "dalle", "midjourney", "stable diffusion", "stablediffusion",
    "comfyui", "automatic1111", "novelai", "firefly", "invokeai", "civitai", "bing_creator",
    "openai", "imagen", "gemini"
]

C2PA_KNOWN_GENERATORS = [
    ("ChatGPT", ["chatgpt"]),
    ("OpenAI / DALL-E", ["openai", "dall-e", "dalle"]),
    ("Adobe Firefly", ["firefly", "adobe firefly"]),
    ("Google Imagen / Gemini", ["imagen", "gemini", "google"]),
    ("Midjourney", ["midjourney"]),
    ("Microsoft Designer", ["microsoft designer", "bing image creator", "bing_creator"]),
    ("Stable Diffusion", ["stable diffusion", "stablediffusion", "comfyui", "automatic1111"]),
    ("Adobe Photoshop", ["photoshop"]),
    ("Truepic", ["truepic"]),
    ("Leica", ["leica"]),
    ("Sony", ["sony"]),
    ("Nikon", ["nikon"]),
    ("Canon", ["canon"]),
]

AI_C2PA_KEYWORDS = [
    "trainedalgorithmicmedia",
    "compositewithtrainedalgorithmicmedia",
    "chatgpt",
    "openai",
    "dall-e",
    "dalle",
    "firefly",
    "midjourney",
    "imagen",
    "gemini",
    "stable diffusion",
    "stablediffusion",
    "microsoft designer",
    "bing_creator",
]


def _extract_c2pa_bytes(image_path: str) -> bytes:
    """Extracts C2PA / JUMBF / provenance payload bytes from JPEG, PNG, or WebP files."""
    with open(image_path, "rb") as f:
        data = f.read()

    chunks = []

    # JPEG: APP11 (0xFFEB) holds JUMBF/C2PA boxes, APP1 (0xFFE1) may hold XMP provenance
    if data.startswith(b"\xff\xd8"):
        pos = 2
        n = len(data)
        while pos + 4 <= n:
            if data[pos] != 0xFF:
                break
            marker = data[pos + 1]
            pos += 2
            if marker in (0xD8, 0xD9):  # SOI / EOI
                continue
            if marker == 0xDA:  # SOS - image scan data starts
                break
            if pos + 2 > n:
                break
            seg_len = struct.unpack(">H", data[pos:pos + 2])[0]
            seg_data = data[pos + 2:pos + seg_len]
            pos += seg_len
            if marker == 0xEB:  # APP11 (JUMBF / C2PA)
                chunks.append(seg_data)
            elif marker == 0xE1 and (b"c2pa" in seg_data.lower() or b"trainedalgorithmicmedia" in seg_data.lower()):
                chunks.append(seg_data)

    # PNG: caBX chunk holds C2PA JUMBF, iTXt/tEXt/zTXt may hold XMP provenance
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        pos = 8
        n = len(data)
        while pos + 8 <= n:
            length = struct.unpack(">I", data[pos:pos + 4])[0]
            chunk_type = data[pos + 4:pos + 8]
            chunk_data = data[pos + 8:pos + 8 + length]
            pos += 12 + length
            if chunk_type == b"caBX":
                chunks.append(chunk_data)
            elif chunk_type in (b"iTXt", b"tEXt") and (
                b"c2pa" in chunk_data.lower() or b"trainedalgorithmicmedia" in chunk_data.lower()
            ):
                chunks.append(chunk_data)
            if chunk_type == b"IEND":
                break

    # WebP: RIFF .... WEBP with C2PA or XMP chunks
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        pos = 12
        n = len(data)
        while pos + 8 <= n:
            fourcc = data[pos:pos + 4]
            size = struct.unpack("<I", data[pos + 4:pos + 8])[0]
            chunk_data = data[pos + 8:pos + 8 + size]
            pos += 8 + size + (size % 2)
            if fourcc in (b"C2PA", b"JUMB"):
                chunks.append(chunk_data)
            elif fourcc == b"XMP " and (
                b"c2pa" in chunk_data.lower() or b"trainedalgorithmicmedia" in chunk_data.lower()
            ):
                chunks.append(chunk_data)

    return b"\n".join(chunks)


def _detect_content_credentials(image_path: str) -> Dict[str, Any]:
    """
    Optional check for C2PA / Content Credentials metadata.
    Uses `c2pa` package if installed, with a built-in pure-Python JUMBF/chunk scanner fallback.
    """
    # 1. Try optional c2pa-python package if available
    try:
        import c2pa  # type: ignore

        reader = c2pa.Reader.from_file(image_path)
        manifest_json = reader.json()
        manifest = json.loads(manifest_json) if isinstance(manifest_json, str) else manifest_json
        active_id = manifest.get("active_manifest")
        manifests = manifest.get("manifests", {})
        active = manifests.get(active_id, {}) if active_id else {}
        generator = active.get("claim_generator") or ""
        if not generator:
            info_list = active.get("claim_generator_info") or []
            if info_list and isinstance(info_list, list):
                generator = info_list[0].get("name", "")
        raw_lower = json.dumps(manifest).lower()
        is_ai = any(kw in raw_lower for kw in AI_C2PA_KEYWORDS)
        return {
            "present": True,
            "generator": generator.strip() or "Unknown generator",
            "is_ai": is_ai,
        }
    except ImportError:
        pass
    except Exception:
        # Either no manifest or failed to parse via c2pa-python; fall through to lightweight scanner
        pass

    # 2. Built-in lightweight C2PA / JUMBF chunk scanner (works on Vercel with zero native deps)
    try:
        payload = _extract_c2pa_bytes(image_path)
    except Exception:
        return {"present": False, "generator": None, "is_ai": False}

    if not payload:
        return {"present": False, "generator": None, "is_ai": False}

    payload_lower = payload.lower()
    has_c2pa_marker = any(
        marker in payload_lower
        for marker in (b"c2pa", b"jumb", b"c2ma", b"c2cl", b"trainedalgorithmicmedia")
    )
    if not has_c2pa_marker:
        return {"present": False, "generator": None, "is_ai": False}

    decoded = payload.decode("utf-8", errors="ignore")
    decoded_lower = decoded.lower()

    generator: Optional[str] = None
    for display_name, patterns in C2PA_KNOWN_GENERATORS:
        if any(p in decoded_lower for p in patterns):
            generator = display_name
            break

    if generator is None:
        # Look for claim_generator or softwareAgent strings inside CBOR/JSON text
        match = re.search(
            r"(?:claim_generator|softwareAgent|claim_generator_info)[^A-Za-z0-9]{1,12}([A-Za-z0-9][A-Za-z0-9 ._\-/]{2,48})",
            decoded,
        )
        if match:
            candidate = match.group(1).strip(" ._-/\x00")
            if candidate and not candidate.lower().startswith("c2pa"):
                generator = candidate

    if not generator:
        generator = "Unknown generator"

    is_ai = any(kw in decoded_lower for kw in AI_C2PA_KEYWORDS)
    return {
        "present": True,
        "generator": generator,
        "is_ai": is_ai,
    }


class MetadataDetector(BaseDetector):
    def analyze(self, image_path: str) -> dict:
        """
        Extracts EXIF metadata, PNG text chunks, and optional C2PA Content Credentials,
        checking for editing software or AI generator signatures.
        Never inspects the file name.
        """
        try:
            img = Image.open(image_path)

            exif_raw = None
            if hasattr(img, "_getexif") and callable(img._getexif):
                try:
                    exif_raw = img._getexif()
                except Exception:
                    exif_raw = None

            exif_data = {}
            if exif_raw:
                for tag_id, value in exif_raw.items():
                    tag = ExifTags.TAGS.get(tag_id, tag_id)
                    if isinstance(value, bytes):
                        try:
                            value = value.decode("utf-8", errors="ignore").strip("\x00")
                        except Exception:
                            value = str(value)
                    exif_data[str(tag)] = str(value)

            png_info_str = ""
            if hasattr(img, "info") and isinstance(img.info, dict):
                for k, v in img.info.items():
                    if isinstance(v, bytes):
                        v_str = v.decode("utf-8", errors="ignore")
                    elif isinstance(v, str):
                        v_str = v
                    else:
                        continue
                    # Ignore generic PIL/ICC binary metadata keys if not textual
                    png_info_str += f" {k} {v_str}"

            make = exif_data.get("Make", "").strip()
            model = exif_data.get("Model", "").strip()
            software = exif_data.get("Software", "").strip()
            image_desc = exif_data.get("ImageDescription", "").strip()
            user_comment = exif_data.get("UserComment", "").strip()

            # Filename is intentionally excluded so renaming a file never alters any signal.
            all_text_metadata = f"{software} {image_desc} {user_comment} {png_info_str}".lower()

            flags = []
            metadata_score = 0.0

            # 1. Optional Content Credentials (C2PA) check
            c2pa_info = _detect_content_credentials(image_path)
            if c2pa_info["present"]:
                flags.append(f"Content Credentials found: {c2pa_info['generator']}")
                if c2pa_info["is_ai"]:
                    flags.append(f"AI generator signature detected in Content Credentials: {c2pa_info['generator']}")
                    metadata_score = max(metadata_score, 0.95)

            # 2. Check AI Generator signatures in Metadata (EXIF / PNG chunks)
            ai_detected = [sig for sig in AI_GENERATOR_SIGNATURES if sig in all_text_metadata]
            if ai_detected:
                flags.append(f"AI generator signature detected in file metadata: {', '.join(ai_detected)}")
                metadata_score = max(metadata_score, 0.95)

            # 3. Check Editing Software signatures
            edit_detected = [sig for sig in EDITING_SOFTWARE_SIGNATURES if sig in all_text_metadata]
            if edit_detected:
                flags.append(f"Editing software signature detected: {', '.join(edit_detected)}")
                metadata_score = max(metadata_score, 0.6)

            # 4. Camera hardware verification
            has_camera = bool(make or model)
            if has_camera:
                flags.append(f"Camera metadata verified: {make} {model}".strip())
            elif not flags:
                if not exif_raw:
                    flags.append("EXIF camera metadata absent (common for web exports)")
                else:
                    flags.append("No editing or AI signatures found in metadata")

            return {
                "has_exif": bool(exif_raw),
                "metadata_score": round(metadata_score, 4),
                "camera_make": make or None,
                "camera_model": model or None,
                "software": software or None,
                "content_credentials": c2pa_info,
                "flags": flags,
                "raw_exif": exif_data,
                "status": "success"
            }

        except Exception as e:
            logger.warning(f"Error reading metadata for {image_path}: {e}")
            return {
                "has_exif": False,
                "metadata_score": 0.0,
                "camera_make": None,
                "camera_model": None,
                "software": None,
                "content_credentials": {"present": False, "generator": None, "is_ai": False},
                "flags": ["Could not read metadata (standard image file)"],
                "raw_exif": {},
                "status": "warning"
            }
