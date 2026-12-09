import io
import gradio as gr
from fastapi import FastAPI, File, HTTPException, UploadFile
from PIL import Image
from transformers import pipeline
import uvicorn

MODEL_NAME = "umm-maybe/AI-image-detector"
classifier = pipeline("image-classification", model=MODEL_NAME)


def predict_image(image: Image.Image) -> dict:
    """Run umm-maybe/AI-image-detector on a PIL image and return {label, score}."""
    if image is None:
        return {"error": "No image provided"}
    rgb_image = image.convert("RGB")
    results = classifier(rgb_image)
    top = max(results, key=lambda item: float(item["score"]))
    return {
        "label": str(top["label"]),
        "score": round(float(top["score"]), 4),
    }


demo = gr.Interface(
    fn=predict_image,
    inputs=gr.Image(type="pil", label="Upload Image"),
    outputs=gr.JSON(label="Prediction"),
    title="DeepVerify AI Image Detector",
    description="Classifies images using umm-maybe/AI-image-detector and returns {label, score}.",
    api_name="predict",
)

fastapi_app = FastAPI(title="DeepVerify AI Detector Space")


@fastapi_app.get("/health")
def health():
    return {"status": "ok", "model": MODEL_NAME}


@fastapi_app.post("/predict")
async def predict_endpoint(file: UploadFile = File(...)):
    try:
        raw_bytes = await file.read()
        img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid image file: {exc}")
    return predict_image(img)


app = gr.mount_gradio_app(fastapi_app, demo, path="/")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=7860)
