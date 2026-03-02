"""
Clean exported ride data: drop junk, outliers, and save a single CSV for training.
Reads: data/bookings_rides.csv (primary) or data/estimates_rides.csv
Writes: data/rides_cleaned.csv
"""
import sys
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

# Prefer completed bookings (actual fares); fallback to estimates
BOOKINGS_PATH = DATA_DIR / "bookings_rides.csv"
ESTIMATES_PATH = DATA_DIR / "estimates_rides.csv"
OUT_PATH = DATA_DIR / "rides_cleaned.csv"


def clean_bookings(df: pd.DataFrame) -> pd.DataFrame:
    """Clean bookings_rides DataFrame for fare model."""
    # Required columns for fare prediction
    required = ["total_fare", "distance_km", "duration_min", "base_fee"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        print(f"Missing columns: {missing}. Skip or use estimates.")
        return pd.DataFrame()
    df = df.dropna(subset=required)
    # Drop zero/negative fare or distance/duration
    df = df[(df["total_fare"] > 0) & (df["distance_km"] > 0) & (df["duration_min"] >= 0)]
    # Reasonable bounds (tune per your market)
    df = df[df["total_fare"] <= 50000]
    df = df[df["distance_km"] <= 500]
    df = df[df["duration_min"] <= 600]
    df = df.drop_duplicates(subset=["booking_id"], keep="first")
    return df


def clean_estimates(df: pd.DataFrame) -> pd.DataFrame:
    """Clean estimates_rides DataFrame for fare model."""
    required = ["final_amount", "trip_distance_km", "duration_min", "base_fare"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        print(f"Missing columns: {missing}")
        return pd.DataFrame()
    df = df.dropna(subset=required)
    df = df[(df["final_amount"] > 0) & (df["trip_distance_km"] > 0) & (df["duration_min"] >= 0)]
    df = df[df["final_amount"] <= 50000]
    df = df[df["trip_distance_km"] <= 500]
    df = df[df["duration_min"] <= 600]
    # Rename to same schema as bookings for unified training
    df = df.rename(columns={
        "final_amount": "total_fare",
        "trip_distance_km": "distance_km",
        "base_fare": "base_fee",
    })
    return df


def main():
    if BOOKINGS_PATH.exists():
        df = pd.read_csv(BOOKINGS_PATH)
        df = clean_bookings(df)
        print(f"Bookings: {len(df)} rows after cleaning")
    else:
        df = pd.DataFrame()
    if df.empty and ESTIMATES_PATH.exists():
        df = pd.read_csv(ESTIMATES_PATH)
        df = clean_estimates(df)
        print(f"Estimates: {len(df)} rows after cleaning")
    if df.empty:
        print("No data to clean. Run export_rides_to_csv.py first and ensure MONGO_URI is set.")
        sys.exit(1)
    # Ensure standard columns for training (city/vehicle for categorical features)
    for col in ["city_id", "vehicle_type_id", "city_name", "vehicle_type_name", "surge_applied", "hour", "day_of_week", "min_fee"]:
        if col not in df.columns:
            df[col] = None
    df.to_csv(OUT_PATH, index=False)
    print(f"Saved {len(df)} rows to {OUT_PATH}")


if __name__ == "__main__":
    main()
