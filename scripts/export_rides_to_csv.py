"""
Export ride data from MongoDB to CSV for fare prediction.
Uses: estimates_rides, bookings_rides, cities, vehicleTypes.

Set MONGO_URI in .env or environment, then run:
  python scripts/export_rides_to_csv.py

Exports last 6 months by default. Outputs:
  - data/bookings_rides.csv
  - data/estimates_rides.csv
  - data/cities.csv
  - data/vehicle_types.csv
"""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from pymongo import MongoClient

# Load .env from project root
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

MONGO_URI = os.getenv("MONGO_URI")
if not MONGO_URI:
    print("ERROR: Set MONGO_URI in .env (see .env.example)")
    sys.exit(1)

# Default: last 6 months
MONTHS_BACK = int(os.getenv("EXPORT_MONTHS", "6"))
CUTOFF = datetime.utcnow() - timedelta(days=MONTHS_BACK * 30)

OUT_DIR = BASE_DIR / "data"
OUT_DIR.mkdir(exist_ok=True)


def safe_float(v, default=None):
    if v is None or v == "":
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def safe_int(v, default=None):
    if v is None or v == "":
        return default
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def export_bookings_rides(client):
    """Export completed bookings (actual trip data) to CSV."""
    db = client.get_database()
    coll = db.get_collection("bookings_rides")
    # Completed = 12
    cursor = coll.find(
        {"bookingStatus": 12, "createdDate": {"$gte": CUTOFF}},
        {
            "createdDate": 1,
            "cityId": 1,
            "cityName": 1,
            "vehicleType": 1,
            "surgeApplied": 1,
            "invoice": 1,
            "reqpyalod": 1,
        },
    )
    rows = []
    for doc in cursor:
        inv = doc.get("invoice") or {}
        vt = doc.get("vehicleType") or {}
        req = doc.get("reqpyalod") or {}
        created = doc.get("createdDate")
        if isinstance(created, datetime):
            hour = created.hour
            day_of_week = created.weekday()
        else:
            hour = day_of_week = None
        city_id = doc.get("cityId")
        city_id_str = str(city_id) if city_id is not None else ""
        vt_id = vt.get("typeId") or vt.get("_id")
        vehicle_type_id_str = str(vt_id) if vt_id is not None else ""
        rows.append({
            "booking_id": str(doc.get("_id", "")),
            "created_date": created.isoformat() if isinstance(created, datetime) else "",
            "hour": hour,
            "day_of_week": day_of_week,
            "city_id": city_id_str,
            "city_name": doc.get("cityName") or "",
            "vehicle_type_id": vehicle_type_id_str,
            "vehicle_type_name": vt.get("typeName") or "",
            "base_fee": safe_float(inv.get("baseFee")),
            "min_fee": safe_float(inv.get("minFee")),
            "distance_km": safe_float(inv.get("distanceFinal")) or safe_float(req.get("distance")),
            "duration_min": safe_float(inv.get("time")) or safe_float(inv.get("timeCalc")) or safe_float(req.get("duration")),
            "total_fare": safe_float(inv.get("total")),
            "estimate_fare": safe_float(inv.get("estimateFare")),
            "surge_applied": bool(doc.get("surgeApplied")) or (doc.get("surgePrice", 1) != 1),
        })
    if not rows:
        print("No completed bookings in date range.")
        return
    df = pd.DataFrame(rows)
    out_path = OUT_DIR / "bookings_rides.csv"
    df.to_csv(out_path, index=False)
    print(f"Exported {len(df)} rows to {out_path}")


def export_estimates_rides(client):
    """Export fare estimates to CSV."""
    db = client.get_database()
    coll = db.get_collection("estimates_rides")
    cursor = coll.find(
        {"time": {"$gte": CUTOFF}},
        {
            "time": 1,
            "pickupCityId": 1,
            "cityName": 1,
            "vtId": 1,
            "vehicleTypeName": 1,
            "baseFare": 1,
            "pricePerMiles": 1,
            "pricePerMin": 1,
            "minFee": 1,
            "freeDistance": 1,
            "freeMinutes": 1,
            "tripDistanceInMeter": 1,
            "duration": 1,
            "finalAmount": 1,
            "finalAmtWithDiscount": 1,
            "totalWithoutDiscount": 1,
            "surgeApplied": 1,
        },
    )
    rows = []
    for doc in cursor:
        t = doc.get("time")
        if isinstance(t, datetime):
            hour = t.hour
            day_of_week = t.weekday()
        else:
            hour = day_of_week = None
        dist_m = safe_float(doc.get("tripDistanceInMeter"))
        dist_km = (dist_m / 1000.0) if dist_m is not None else None
        dur = doc.get("duration")
        if isinstance(dur, str):
            dur = safe_float(dur.replace(",", "."))
        else:
            dur = safe_float(dur)
        final = safe_float(doc.get("finalAmount")) or safe_float(doc.get("totalWithoutDiscount"))
        est_city_id = doc.get("pickupCityId")
        est_city_id_str = str(est_city_id) if est_city_id is not None else ""
        est_vt_id = doc.get("vtId")
        est_vehicle_type_id_str = str(est_vt_id) if est_vt_id is not None else ""
        rows.append({
            "estimate_id": str(doc.get("_id", "")),
            "time": t.isoformat() if isinstance(t, datetime) else "",
            "hour": hour,
            "day_of_week": day_of_week,
            "city_id": est_city_id_str,
            "city_name": doc.get("cityName") or "",
            "vehicle_type_id": est_vehicle_type_id_str,
            "vehicle_type_name": doc.get("vehicleTypeName") or "",
            "base_fare": safe_float(doc.get("baseFare")),
            "price_per_km": safe_float(doc.get("pricePerMiles")),
            "price_per_min": safe_float(doc.get("pricePerMin")),
            "min_fee": safe_float(doc.get("minFee")),
            "free_distance_km": safe_float(doc.get("freeDistance")),
            "free_minutes": safe_float(doc.get("freeMinutes")),
            "trip_distance_km": dist_km,
            "duration_min": dur,
            "final_amount": final,
            "surge_applied": bool(doc.get("surgeApplied")),
        })
    if not rows:
        print("No estimates in date range.")
        return
    df = pd.DataFrame(rows)
    out_path = OUT_DIR / "estimates_rides.csv"
    df.to_csv(out_path, index=False)
    print(f"Exported {len(df)} rows to {out_path}")


def export_cities(client):
    """Export cities collection to CSV."""
    db = client.get_database()
    coll = db.get_collection("cities")
    cursor = coll.find({}, {"_id": 1, "cityName": 1, "countryId": 1})
    rows = []
    for doc in cursor:
        rows.append({
            "city_id": str(doc.get("_id", "")),
            "city_name": doc.get("cityName") or "",
            "country_id": str(doc.get("countryId", "")) if doc.get("countryId") else "",
        })
    if not rows:
        print("No cities found.")
        return
    df = pd.DataFrame(rows)
    out_path = OUT_DIR / "cities.csv"
    df.to_csv(out_path, index=False)
    print(f"Exported {len(df)} rows to {out_path}")


def export_vehicle_types(client):
    """Export vehicleTypes collection to CSV."""
    db = client.get_database()
    coll = db.get_collection("vehicleTypes")
    cursor = coll.find({}, {"_id": 1, "typeName": 1})
    rows = []
    for doc in cursor:
        name = doc.get("typeName")
        if isinstance(name, dict):
            name = name.get("en") or name.get(list(name.keys())[0]) if name else ""
        elif name is None:
            name = ""
        rows.append({
            "vehicle_type_id": str(doc.get("_id", "")),
            "vehicle_type_name": name,
        })
    if not rows:
        print("No vehicle types found.")
        return
    df = pd.DataFrame(rows)
    out_path = OUT_DIR / "vehicle_types.csv"
    df.to_csv(out_path, index=False)
    print(f"Exported {len(df)} rows to {out_path}")


def main():
    print(f"Connecting to MongoDB (exporting from {CUTOFF.date()} to now)...")
    client = MongoClient(MONGO_URI)
    try:
        client.admin.command("ping")
    except Exception as e:
        print(f"Connection failed: {e}")
        sys.exit(1)
    export_bookings_rides(client)
    export_estimates_rides(client)
    export_cities(client)
    export_vehicle_types(client)
    client.close()
    print("Done.")


if __name__ == "__main__":
    main()
