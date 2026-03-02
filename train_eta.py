"""
Train ETA model (driver arrival at pickup in minutes).
Uses: distance_km, hour + day_of_week, traffic_level, city_name (categorical).
Reads: data/eta_training.csv
Writes: eta_model.pkl, eta_encoder.joblib

CSV columns: distance_km, hour, day_of_week, traffic_level, city_name, eta_minutes
Example: 3.2, 9, Monday, heavy, Bengaluru, 12.5

Run: python train_eta.py
"""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import OneHotEncoder

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "eta_training.csv"
MODEL_PATH = BASE_DIR / "eta_model.pkl"
ENCODER_PATH = BASE_DIR / "eta_encoder.joblib"

NUM_FEATURE_COLS = ["distance_km", "hour"]
CAT_FEATURE_COLS = ["day_of_week", "traffic_level", "city_name"]
TARGET_COL = "eta_minutes"


def _make_synthetic_data(path: Path) -> pd.DataFrame:
    """Create minimal synthetic ETA data so the pipeline runs and API works."""
    np.random.seed(42)
    rows = []
    cities = ["Bengaluru", "Mumbai", "Delhi"]
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    traffic = ["low", "medium", "heavy"]
    for _ in range(200):
        dist = round(np.random.uniform(0.5, 15), 1)
        hour = np.random.randint(0, 24)
        # ETA ~ base + distance*2 + traffic factor (heavy +50%)
        base = 3
        traffic_mult = {"low": 1.0, "medium": 1.3, "heavy": 1.6}[np.random.choice(traffic)]
        eta = max(2, base + dist * 2 * traffic_mult + np.random.normal(0, 2))
        rows.append({
            "distance_km": dist,
            "hour": hour,
            "day_of_week": np.random.choice(days),
            "traffic_level": np.random.choice(traffic),
            "city_name": np.random.choice(cities),
            "eta_minutes": round(eta, 1),
        })
    df = pd.DataFrame(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    print(f"Created synthetic {path} ({len(df)} rows). Replace with real data and re-run to train on real ETAs.")
    return df


def main():
    if not DATA_PATH.exists():
        print(f"Missing {DATA_PATH}. Creating synthetic data for testing.")
        df = _make_synthetic_data(DATA_PATH)
    else:
        df = pd.read_csv(DATA_PATH)

    if TARGET_COL not in df.columns:
        print(f"Missing column: {TARGET_COL}. Required columns: {NUM_FEATURE_COLS + CAT_FEATURE_COLS + [TARGET_COL]}")
        return
    for c in NUM_FEATURE_COLS + CAT_FEATURE_COLS:
        if c not in df.columns:
            df[c] = "" if c in CAT_FEATURE_COLS else 0

    df = df.dropna(subset=NUM_FEATURE_COLS + [TARGET_COL])
    df = df[(df["distance_km"] > 0) & (df["eta_minutes"] > 0) & (df["eta_minutes"] <= 120)]
    if df.empty:
        print("No valid rows after cleaning.")
        return

    for col in CAT_FEATURE_COLS:
        df[col] = df[col].fillna("").astype(str)

    X_num = df[NUM_FEATURE_COLS].astype(float)
    y = df[TARGET_COL].astype(float)

    encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    X_cat = df[CAT_FEATURE_COLS]
    X_cat_encoded = encoder.fit_transform(X_cat)
    joblib.dump(encoder, ENCODER_PATH)
    print(f"Fitted encoder for {CAT_FEATURE_COLS} -> {ENCODER_PATH}")

    X = np.hstack([X_num.values, X_cat_encoded])

    model = LinearRegression()
    model.fit(X, y)
    joblib.dump(model, MODEL_PATH)
    print(f"Model saved to {MODEL_PATH}")

    pred = model.predict(X)
    mae = np.mean(np.abs(y.values - pred))
    print(f"Train MAE: {mae:.2f} min")


if __name__ == "__main__":
    main()
