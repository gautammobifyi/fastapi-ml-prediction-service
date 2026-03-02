from fastapi import FastAPI, HTTPException
from schemas import PredictionRequest, PredictionResponse
import joblib
import pandas as pd
import os

from pathlib import Path

app = FastAPI(
    title="FastAPI Tutorial",
    version="0.1.0",
)

# Load model at startup if available and valid
BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "calories_model.pkl"
model = None
if MODEL_PATH.exists():
    try:
        model = joblib.load(MODEL_PATH)
    except Exception as e:
        # Corrupted/invalid .pkl or wrong format - app still runs, /predict returns 503
        import warnings
        warnings.warn(f"Could not load model from {MODEL_PATH}: {e}")


@app.get("/")
def health():
    return {"message": "API is running"}


@app.post("/predict", response_model=PredictionResponse)
def predict(request: PredictionRequest):
    if model is None:
        raise HTTPException(status_code=503, detail="Model not loaded")

    X = pd.DataFrame(
        [[request.duration, request.pulse, request.maxpulse]],
        columns=["Duration", "Pulse", "Maxpulse"],
    )

    prediction = model.predict(X)

    return PredictionResponse(
        predicted_calories=round(float(prediction[0]), 2)
    )
