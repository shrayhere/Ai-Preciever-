# DeepVerify

Upload a photo and it tells you whether it looks real, edited, or AI-generated, and shows you why.

Most "AI image detectors" give you one percentage and nothing else, and they often flag ordinary WhatsApp photos as fake because of the compression. I wanted something that checks a few independent signals and shows each one, so you can judge the verdict yourself.

**Live demo:** https://deepverify-beige.vercel.app

The hosted demo runs in lite mode. The forensic checks run live, but the AI model is too big for Vercel's free tier, so it only runs when you install the app locally (steps below).

## What it checks

| Check | What it's looking for |
|---|---|
| AI model | A Hugging Face Vision Transformer (`umm-maybe/AI-image-detector`) trained to tell camera photos from generated images |
| Error Level Analysis | Re-saves the image and compares compression, so edited areas stand out |
| FFT noise | Repeating grid patterns that image generators tend to leave behind |
| Block noise | Patches whose noise doesn't match the rest of the photo (pasted or spliced areas) |
| Metadata | Camera make and model, editing software like Photoshop or Canva, AI generator tags |

A scoring step weighs the model's opinion against the forensic evidence, so a heavily compressed real photo doesn't get labelled AI on the model score alone. You get one of three verdicts (**Likely Authentic**, **Possibly Manipulated**, **Likely AI-Generated**), plus the sub-scores, the EXIF data and an ELA heatmap. Recent scans show up in a history log.

## How it's built

- **Backend:** Flask and SQLite
- **Image analysis:** Pillow, NumPy and ExifRead
- **AI model:** PyTorch with Hugging Face Transformers
- **Frontend:** Jinja templates with custom CSS and JS
- **Hosting:** Vercel (lite mode)

## Run it locally (with the AI model)

```bash
git clone https://github.com/shrayhere/Ai-Preciever-.git
cd Ai-Preciever-
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
pip install torch transformers  # the AI model; first run downloads it
python app.py
```

Open http://127.0.0.1:5000. If you skip the `torch transformers` line, it runs in lite mode like the live demo.

## Worth knowing

- No detector is perfect. Treat the result as evidence to look at, not proof.
- Brand-new image generators may slip past the model until it's retrained.

## Next

- Host the model on a Hugging Face Space so the live demo runs the full check
- Batch uploads and a downloadable PDF report

Made by **Shaurya Gupta** · [LinkedIn](https://linkedin.com/in/shaurya-gupta-26533b397)
