# Fare prediction pipeline

End-to-end: **MongoDB → CSV → clean → train → API**.

## 1. Set MongoDB connection

Create a `.env` file in the project root (copy from `.env.example`):

```env
MONGO_URI=mongodb://user:password@host:27017/yourdb?authSource=admin
```

Optional: `EXPORT_MONTHS=6` (default) to export last N months.

## 2. Install dependencies

```bash
pip install -r requirements.txt
```

## 3. Export data from MongoDB

Reads **bookings_rides** (completed trips) and **estimates_rides** (fare estimates). Writes CSVs under `data/`.

```bash
python scripts/export_rides_to_csv.py
```

Outputs:
- `data/bookings_rides.csv` – completed bookings (bookingStatus=12), last 6 months
- `data/estimates_rides.csv` – fare estimates, same date range

## 4. Clean data

Drops missing/invalid values and obvious outliers (e.g. fare &lt;= 0, distance &gt; 500 km).

```bash
python scripts/clean_rides_data.py
```

Output: `data/rides_cleaned.csv` (used for training).

## 5. Train fare model

Trains on `distance_km`, `duration_min`, `base_fee` → predicts `total_fare`. Saves `fare_model.pkl`.

```bash
python train_fare.py
```

## 6. Run API and call fare prediction

```bash
uvicorn app:app --reload
```

**Fare prediction endpoint:**

```bash
POST /predict/fare
Content-Type: application/json

{
  "distance_km": 2.2,
  "duration_min": 5,
  "base_fee": 44.8
}
```

Response: `{"predicted_fare": 66.25}`

---

**Collections used**

| Collection         | Purpose                          |
|--------------------|----------------------------------|
| `bookings_rides`   | Actual completed trips (primary) |
| `estimates_rides`  | Pre-trip fare estimates          |

Cleaning prefers bookings; if that CSV is missing, it uses estimates. Training uses the same numeric features so either source works.


   pip install -r requirements.txt
   python scripts/export_rides_to_csv.py
   python scripts/clean_rides_data.py
   python train_fare.py
   uvicorn app:app --reload
