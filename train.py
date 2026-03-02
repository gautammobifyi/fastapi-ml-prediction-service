"""
Train calories prediction model and save as calories_model.pkl.
Run: python train.py
"""
import joblib
import pandas as pd
from pathlib import Path
from sklearn.linear_model import LinearRegression

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data.csv"
MODEL_PATH = BASE_DIR / "calories_model.pkl"

def main():
    # Load data (CSV has leading whitespace, space-separated)
    df = pd.read_csv(DATA_PATH, sep=r"\s+", skiprows=1)
    df.columns = [c.strip() for c in df.columns]
    # Keep only rows with all required values
    df = df[["Duration", "Pulse", "Maxpulse", "Calories"]].dropna()

    X = df[["Duration", "Pulse", "Maxpulse"]]
    y = df["Calories"]

    model = LinearRegression()
    model.fit(X, y)

    joblib.dump(model, MODEL_PATH)
    print(f"Model saved to {MODEL_PATH}")

if __name__ == "__main__":
    main()
