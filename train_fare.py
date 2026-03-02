"""
Train fare prediction model from cleaned ride data.
Uses: distance_km, duration_min, base_fee + city_name, vehicle_type_name (categorical).
Reads: data/rides_cleaned.csv
Writes: fare_model.pkl, fare_encoder.joblib

Run after export and clean:
  python scripts/export_rides_to_csv.py
  python scripts/clean_rides_data.py
  python train_fare.py
"""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "rides_cleaned.csv"
MODEL_PATH = BASE_DIR / "fare_model.pkl"
ENCODER_PATH = BASE_DIR / "fare_encoder.joblib"

NUM_FEATURE_COLS = ["distance_km", "duration_min", "base_fee"]
CAT_FEATURE_COLS = ["city_name", "vehicle_type_name"]
TARGET_COL = "total_fare"
RANDOM_STATE = 42
TEST_SIZE = 0.2


def main():
    if not DATA_PATH.exists():
        print(f"Missing {DATA_PATH}. Run export and clean scripts first.")
        return
    df = pd.read_csv(DATA_PATH)
    if TARGET_COL not in df.columns:
        print(f"Missing column: {TARGET_COL}")
        return
    for c in NUM_FEATURE_COLS:
        if c not in df.columns:
            print(f"Missing column: {c}")
            return

    # Fill categoricals: use empty string for missing so encoder sees consistent "unknown"
    for col in CAT_FEATURE_COLS:
        if col not in df.columns:
            df[col] = ""
        else:
            df[col] = df[col].fillna("").astype(str)

    X_num = df[NUM_FEATURE_COLS].astype(float)
    y = df[TARGET_COL].astype(float)

    encoder = None
    X_cat_encoded = None
    if all(c in df.columns for c in CAT_FEATURE_COLS):
        X_cat = df[CAT_FEATURE_COLS].fillna("").astype(str)
        encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
        X_cat_encoded = encoder.fit_transform(X_cat)
        joblib.dump(encoder, ENCODER_PATH)
        print(f"Fitted encoder for {CAT_FEATURE_COLS} -> {ENCODER_PATH}")

    if X_cat_encoded is not None:
        X = np.hstack([X_num.values, X_cat_encoded])
    else:
        X = X_num.values

    X_train, X_holdout, y_train, y_holdout = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=RANDOM_STATE
    )
    df_holdout = df.loc[y_holdout.index].copy()

    model = LinearRegression()
    model.fit(X_train, y_train)
    joblib.dump(model, MODEL_PATH)
    print(f"Model saved to {MODEL_PATH}")

    # Evaluation on holdout
    y_pred_ml = model.predict(X_holdout)
    mae_ml = np.mean(np.abs(y_holdout - y_pred_ml))
    rmse_ml = np.sqrt(np.mean((y_holdout - y_pred_ml) ** 2))
    print(f"Holdout: ML  MAE={mae_ml:.2f}, RMSE={rmse_ml:.2f}")

    # Rule-based: in-app formula fare = max(base_fee + distance_fee + time_fee, min_fee)
    # charged_km = max(0, distance_km - free_km), charged_min = max(0, duration_min - free_min)
    rb = df_holdout
    base = rb["base_fee"].astype(float)
    dist_km = rb["distance_km"].astype(float)
    dur_min = rb["duration_min"].astype(float)
    free_km = rb["free_distance_km"].fillna(0).astype(float) if "free_distance_km" in rb.columns else pd.Series(0.0, index=rb.index)
    free_min = rb["free_minutes"].fillna(0).astype(float) if "free_minutes" in rb.columns else pd.Series(0.0, index=rb.index)
    rate_km = rb["price_per_km"].fillna(5.0).astype(float) if "price_per_km" in rb.columns and rb["price_per_km"].notna().any() else 5.0
    rate_min = rb["price_per_min"].fillna(1.5).astype(float) if "price_per_min" in rb.columns and rb["price_per_min"].notna().any() else 1.5
    charged_km = np.maximum((dist_km - free_km).values, 0.0)
    charged_min = np.maximum((dur_min - free_min).values, 0.0)
    r_km = rate_km.values if hasattr(rate_km, "values") else np.full(len(rb), float(rate_km))
    r_min = rate_min.values if hasattr(rate_min, "values") else np.full(len(rb), float(rate_min))
    subtotal = base.values + charged_km * r_km + charged_min * r_min
    min_fee = rb["min_fee"].fillna(60.0).astype(float).values if "min_fee" in rb.columns and rb["min_fee"].notna().any() else np.full(len(rb), 60.0)
    y_pred_rb = np.maximum(subtotal, min_fee)
    mae_rb = np.mean(np.abs(y_holdout.values - y_pred_rb))
    rmse_rb = np.sqrt(np.mean((y_holdout.values - y_pred_rb) ** 2))
    print(f"Holdout: Rule (in-app formula) MAE={mae_rb:.2f}, RMSE={rmse_rb:.2f}")


if __name__ == "__main__":
    main()
