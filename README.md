# DeepVerify (AI-Preciever) — AI Image Authenticity & Deepfake Detection Platform

[![Live Demo](https://img.shields.io/badge/Vercel-Live_Demo-000000?style=for-the-badge&logo=vercel)](https://deepverify-beige.vercel.app)
[![GitHub Repo](https://img.shields.io/badge/GitHub-Ai--Preciever--181717?style=for-the-badge&logo=github)](https://github.com/shrayhere/Ai-Preciever-)

DeepVerify is a web-based multi-signal image forensic analysis platform built with Python, Flask, PyTorch, and Hugging Face Vision Transformers. It evaluates uploaded images (JPG/PNG/WebP, up to 8 MB and 6000×6000 px) to determine whether they are **Likely Authentic**, **Possibly Manipulated**, or **Likely AI-Generated**, providing an explainable breakdown of forensic sub-scores, EXIF/C2PA metadata, signal agreement, and generated Error Level Analysis (ELA) heatmaps.

🌐 **Live Deployment URL:** [https://deepverify-beige.vercel.app](https://deepverify-beige.vercel.app)

---

## 🌟 Key Features

1. **AI Generation Detection (`detectors/ai_detector.py`, `hf_space/`)**
   - Runs `umm-maybe/AI-image-detector` in-process locally when `torch`/`transformers` are installed.
   - On serverless (Vercel), calls a Gradio Hugging Face Space (`hf_space/app.py`) via the `HF_SPACE_URL` environment variable (15s timeout). If unavailable or timed out, the AI check is skipped and confidence is capped rather than faking a score.

2. **Digital Forensics Analysis (`detectors/forensics_detector.py`)**
   - **Error Level Analysis (ELA):** Resaves images at fixed JPEG quality levels to compute pixel difference matrices, highlighting localized compression anomalies.
   - **2D FFT Noise Analysis:** Performs 2D Discrete Fourier Transform analysis to spot high-frequency periodic grid artifacts from generative upsampling.
   - **Block-Level Noise Consistency:** Evaluates variance residual across blocks to detect spliced or pasted regions.
   - **Visual Heatmap Generation:** Generates combined ELA and noise variance color map overlays named with random IDs.

3. **Metadata & Content Credentials (`detectors/metadata_detector.py`)**
   - Audits EXIF headers, PNG chunks, and optional C2PA Content Credentials without ever inspecting filenames.

4. **Multi-Signal Cross-Validation (`scoring/scorer.py`)**
   - Calibrated thresholds cross-validate AI model output with physical ELA/FFT checks, cap confidence when signals disagree or the AI model is skipped, and report which signals agreed.

5. **Privacy & Per-Session Audit Log (`database/models.py`, `templates/index.html`)**
   - Original uploaded images are deleted immediately after analysis; only the generated heatmap is kept.
   - Scan history and **Clear Audit Log** are isolated per browser using a session cookie (on Vercel, SQLite lives in temporary instance storage, so history is kept for the current browser session).

---

## 📁 Repository Structure

```
deepverify/
├── app.py                 # Flask application entry point
├── config.py              # Configuration settings & upload path
├── vercel.json            # Vercel serverless deployment setup
├── requirements.txt       # Lightweight dependencies for Vercel
├── requirements-full.txt  # Full local dependencies (adds torch, transformers)
├── evaluate.py            # Offline evaluation script for data/eval/real and ai
├── docs/
│   └── evaluation.md      # Confusion matrix and before/after tuning results
├── hf_space/              # Gradio Hugging Face Space for remote ViT inference
│   ├── app.py
│   ├── requirements.txt
│   └── README.md
├── README.md              # Project documentation
├── database/
│   ├── db.py              # SQLite connection & schema initialization
│   └── models.py          # ScanRecord model with get_recent and delete_all
├── detectors/
│   ├── base_detector.py   # Base detector class interface
│   ├── ai_detector.py     # AI generation Vision Transformer model
│   ├── forensics_detector.py # ELA, FFT, and noise variance analysis
│   └── metadata_detector.py  # EXIF metadata parser
├── routes/
│   └── main_routes.py     # Application routes (/analyze, /results, /clear_history)
├── scoring/
│   └── scorer.py          # Multi-signal authenticity evaluator
├── static/
│   ├── css/style.css      # Custom dark glassmorphism design system
│   ├── js/main.js         # File upload & clear audit log interactive JS
│   └── uploads/           # Generated visual heatmaps & user uploads
└── templates/
    ├── index.html         # Main upload dashboard & audit log table
    └── results.html       # Visual forensic analysis report view
```

---

## 🛠️ Local Installation & Setup

1. **Clone Repository**
   ```bash
   git clone https://github.com/shrayhere/Ai-Preciever-.git
   cd Ai-Preciever-
   ```

2. **Create & Activate Virtual Environment**
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```

3. **Install Dependencies**
   ```bash
   pip install -r requirements-full.txt
   ```
   *(Vercel uses the lightweight `requirements.txt` and connects to the Hugging Face Space via `HF_SPACE_URL`.)*

4. **Launch Application**
   ```bash
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your web browser.

---

## 🌐 Live Vercel Deployment

- **Live URL:** [https://deepverify-beige.vercel.app](https://deepverify-beige.vercel.app)
- **Required Vercel Env Var:** `HF_SPACE_URL` pointing to the deployed Gradio Space from `hf_space/`
- **Deployment Command:** `vercel --prod`

---

## 📊 Evaluation Results

Measured via `python evaluate.py` on 82 images (`30` real, `52` AI-generated; full table in [docs/evaluation.md](docs/evaluation.md)):

| Metric | Before | After |
| --- | ---: | ---: |
| Accuracy | 46.3% | 59.8% |
| Precision (AI) | 90.0% | 88.0% |
| Recall (AI) | 17.3% | 42.3% |
| Real Photo FPR | 3.3% | 10.0% |

---

## 🔒 Privacy

- Uploaded originals are validated by real file signature (JPG/PNG/WebP, max 8 MB, max 6000 px per side) and deleted immediately after analysis.
- Only the generated ELA/noise heatmap (named with a random ID) is retained.
- History is scoped per browser session cookie and stored in temporary SQLite storage on Vercel.
