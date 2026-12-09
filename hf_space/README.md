---
title: DeepVerify AI Image Detector
emoji: 🔍
colorFrom: yellow
colorTo: gray
sdk: gradio
sdk_version: 5.9.1
app_file: app.py
pinned: false
---

# DeepVerify AI Image Detector

Gradio inference Space running `umm-maybe/AI-image-detector` on CPU and returning `{label, score}`.

- **Gradio UI:** `/`
- **Direct JSON API:** `POST /predict` (multipart field `file`) -> `{"label": "...", "score": 0.99}`
- **Health Check:** `GET /health`
