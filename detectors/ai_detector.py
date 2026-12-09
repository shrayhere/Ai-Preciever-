import json
import logging
import mimetypes
import os
import uuid
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from .base_detector import BaseDetector

logger = logging.getLogger(__name__)

AI_LABELS = ("fake", "ai", "artificial", "synthetic", "generated", "cg")
REAL_LABELS = ("real", "human", "authentic", "natural", "photo")


def _score_from_predictions(predictions: List[Dict[str, Any]]) -> float:
    """Converts Hugging Face classification output [{label, score}, ...] into AI probability [0, 1]."""
    ai_score = 0.0
    found_ai_label = False

    for item in predictions:
        label_lower = str(item.get("label", "")).lower()
        score = float(item.get("score", 0.0))

        if any(k in label_lower for k in AI_LABELS):
            ai_score = max(ai_score, score)
            found_ai_label = True

    if not found_ai_label and predictions:
        top_pred = predictions[0]
        top_label = str(top_pred.get("label", "")).lower()
        top_score = float(top_pred.get("score", 0.0))

        if any(k in top_label for k in REAL_LABELS):
            ai_score = max(0.0, 1.0 - top_score)
        else:
            ai_score = top_score

    return min(1.0, max(0.0, round(float(ai_score), 4)))


def _build_multipart_body(field_name: str, filename: str, file_bytes: bytes, content_type: str):
    boundary = f"----DeepVerifyBoundary{uuid.uuid4().hex}"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode("utf-8") + file_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
    return boundary, body


class AIDetector(BaseDetector):
    DEFAULT_TIMEOUT_SECONDS = 15.0

    def __init__(self, model_name: str = "umm-maybe/AI-image-detector", timeout: float = DEFAULT_TIMEOUT_SECONDS):
        self.model_name = model_name
        self.timeout = timeout
        self._pipe = None
        # On Vercel / AWS Lambda serverless, skip local model weights and use HF_SPACE_URL API instead
        self.is_serverless = bool(
            os.environ.get("VERCEL")
            or os.environ.get("VERCEL_ENV")
            or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
        )
        self._transformers_available = not self.is_serverless

    def _get_pipeline(self):
        if self._pipe is None and self._transformers_available:
            try:
                from transformers import pipeline
                logger.info(f"Loading Vision Transformer model: {self.model_name}")
                self._pipe = pipeline("image-classification", model=self.model_name)
            except Exception as e:
                logger.warning(f"PyTorch/Transformers pipeline not available ({e}).")
                self._transformers_available = False
                self._pipe = None
        return self._pipe

    def _unavailable_result(self, reason: str = "") -> Dict[str, Any]:
        return {
            "available": False,
            "ai_score": None,
            "label": None,
            "raw_predictions": [],
            "status": "skipped",
            "reason": reason,
        }

    def _call_hf_space(self, image_path: str, hf_space_url: str) -> Dict[str, Any]:
        """Calls the remote Hugging Face Space /predict endpoint with a 15-second timeout."""
        endpoint = hf_space_url.strip()
        if not endpoint.startswith(("http://", "https://")):
            endpoint = f"https://{endpoint}"
        if not endpoint.rstrip("/").endswith("/predict"):
            endpoint = f"{endpoint.rstrip('/')}/predict"

        with open(image_path, "rb") as f:
            file_bytes = f.read()

        guessed_type, _ = mimetypes.guess_type(image_path)
        content_type = guessed_type or "application/octet-stream"
        # Use a generic filename so the remote service never sees the original filename
        boundary, body = _build_multipart_body("file", "upload.bin", file_bytes, content_type)

        headers = {
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        }
        hf_token = os.environ.get("HF_TOKEN", "").strip()
        if hf_token:
            headers["Authorization"] = f"Bearer {hf_token}"

        req = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            if resp.status != 200:
                raise RuntimeError(f"HF Space returned HTTP {resp.status}")
            payload = json.loads(resp.read().decode("utf-8"))

        if "label" not in payload or "score" not in payload:
            raise ValueError(f"Unexpected HF Space response payload: {payload}")

        predictions = [{"label": payload["label"], "score": float(payload["score"])}]
        ai_score = _score_from_predictions(predictions)
        return {
            "available": True,
            "ai_score": ai_score,
            "label": "AI" if ai_score >= 0.5 else "Real",
            "raw_predictions": predictions,
            "source": "hf_space",
            "status": "success",
        }

    def analyze(self, image_path: str) -> dict:
        # 1. Local in-process inference when torch/transformers are installed (non-serverless)
        pipe = self._get_pipeline()
        if pipe is not None:
            try:
                results = pipe(image_path)
                ai_score = _score_from_predictions(results)
                return {
                    "available": True,
                    "ai_score": ai_score,
                    "label": "AI" if ai_score >= 0.5 else "Real",
                    "raw_predictions": results,
                    "source": "local",
                    "status": "success",
                }
            except Exception as e:
                logger.warning(f"Local AI pipeline failed ({e}).")

        # 2. Remote Hugging Face Space inference (serverless or local without torch/transformers)
        hf_space_url = os.environ.get("HF_SPACE_URL", "").strip()
        if not hf_space_url:
            logger.info("HF_SPACE_URL is not configured; skipping AI model check.")
            return self._unavailable_result("HF_SPACE_URL not configured")

        try:
            return self._call_hf_space(image_path, hf_space_url)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, RuntimeError) as e:
            logger.warning(f"HF Space call failed or timed out ({e}); skipping AI model check.")
            return self._unavailable_result(str(e))
        except Exception as e:
            logger.warning(f"Unexpected HF Space error ({e}); skipping AI model check.")
            return self._unavailable_result(str(e))
