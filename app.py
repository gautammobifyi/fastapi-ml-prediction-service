from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException

from schemas import EtaRequest, EtaResponse, FareRequest, FareResponse, PredictionRequest, PredictionResponse

app = FastAPI(
    title="FastAPI Tutorial",
    version="0.1.0",
)

BASE_DIR = Path(__file__).resolve().parent

# Calories model (optional)
CALORIES_MODEL_PATH = BASE_DIR / "calories_model.pkl"
model = None
if CALORIES_MODEL_PATH.exists():
    try:
        model = joblib.load(CALORIES_MODEL_PATH)
    except Exception as e:
        import warnings
        warnings.warn(f"Could not load calories model: {e}")

# Fare model and encoder (optional)
FARE_MODEL_PATH = BASE_DIR / "fare_model.pkl"
FARE_ENCODER_PATH = BASE_DIR / "fare_encoder.joblib"
fare_model = None
fare_encoder = None
if FARE_MODEL_PATH.exists():
    try:
        fare_model = joblib.load(FARE_MODEL_PATH)
    except Exception as e:
        import warnings
        warnings.warn(f"Could not load fare model: {e}")
if FARE_ENCODER_PATH.exists():
    try:
        fare_encoder = joblib.load(FARE_ENCODER_PATH)
    except Exception as e:
        import warnings
        warnings.warn(f"Could not load fare encoder: {e}")

# ETA model and encoder (driver arrival at pickup)
ETA_MODEL_PATH = BASE_DIR / "eta_model.pkl"
ETA_ENCODER_PATH = BASE_DIR / "eta_encoder.joblib"
eta_model = None
eta_encoder = None
if ETA_MODEL_PATH.exists():
    try:
        eta_model = joblib.load(ETA_MODEL_PATH)
    except Exception as e:
        import warnings
        warnings.warn(f"Could not load ETA model: {e}")
if ETA_ENCODER_PATH.exists():
    try:
        eta_encoder = joblib.load(ETA_ENCODER_PATH)
    except Exception as e:
        import warnings
        warnings.warn(f"Could not load ETA encoder: {e}")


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


@app.post("/predict/fare", response_model=FareResponse)
def predict_fare(request: FareRequest):
    """Predict trip fare from distance, duration, base fee, and optional city/vehicle type."""
    if fare_model is None:
        raise HTTPException(
            status_code=503,
            detail="Fare model not loaded. Run export → clean → train_fare.py first.",
        )
    X_num = np.array([[request.distance_km, request.duration_min, request.base_fee]])
    if fare_encoder is not None:
        city = request.city_name if request.city_name is not None else ""
        vehicle = request.vehicle_type_name if request.vehicle_type_name is not None else ""
        X_cat = fare_encoder.transform([[city, vehicle]])
        X = np.hstack([X_num, X_cat])
    else:
        X = X_num
    pred = fare_model.predict(X)
    return FareResponse(predicted_fare=round(float(pred[0]), 2))


@app.post("/predict/eta", response_model=EtaResponse)
def predict_eta(request: EtaRequest):
    """Predict minutes for driver to reach pickup (ETA) from distance, time, traffic, city."""
    if eta_model is None or eta_encoder is None:
        raise HTTPException(
            status_code=503,
            detail="ETA model not loaded. Run train_eta.py first.",
        )
    X_num = np.array([[request.distance_km, request.hour]])
    if eta_encoder is not None:
        day = (request.day_of_week or "").strip()
        traffic = (request.traffic_level or "").strip()
        city = (request.city_name or "").strip()
        X_cat = eta_encoder.transform([[day, traffic, city]])
        X = np.hstack([X_num, X_cat])
    else:
        X = X_num
    pred = eta_model.predict(X)
    eta_min = float(pred[0])
    return EtaResponse(eta_minutes=round(max(0.0, eta_min), 2))
