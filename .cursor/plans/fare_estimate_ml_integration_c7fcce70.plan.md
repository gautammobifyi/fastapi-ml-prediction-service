---
name: Fare estimate ML integration
overview: Integrate the FastAPI fare prediction model into the existing Node.js fare estimate API (postAll.js) so the app can show ML-improved prices while keeping rule-based logic as fallback and preserving response shape and estimate storage.
todos: []
isProject: false
---

# Integrate ML fare model into Node fare estimate API

## Current behavior (what the app calls today)

The fare estimate API used by the app is in [postAll.js](d:\api\super-ride-nodejs-api\web\v1\router\customer\fareEstimate\postAll.js):

- **Route:** `POST /customer/fareEstimateAll` (and `POST /customer/fareEstimate` via post.js).
- **Input:** `pickupLatLong`, `dropLatLong`, `pickup`, `drop`, `vehicleTypeId`, `bookingType`, `serviceType`, promo/payment/institute fields, etc.
- **Flow:** Validates zones/cities → loads vehicle types and pricing (baseFee, mileagePrice, timeFee, minFee) → applies surge/custom pricing → **gets distance/duration via Google API** (`distanceCalculation`) → **computes fare per vehicle** in `calculateFinalPrice` (base + time fee + distance fee, min fee, extras, GST) → promo/campaign → **stores estimates** in MongoDB → returns one object per vehicle with `finalAmount`, `finalAmountString`, `estimateId`, etc.

Pricing is **fully rule-based**: no ML today. The formula is:

`total = max(baseFee + tripTimeFee + tripDistanceFee, minFee) + extraFees + GST`.

After `calculateFinalPrice`, for each vehicle you have: `vehicleRes.total`, `vehicleRes.prices.baseFee`, and globals `tripDistanceActual` (km), `tripTimeActual` (minutes).

---

## Goal

Use the FastAPI fare model (trained on historical completed bookings) to improve the price shown to the user, while:

- Keeping the same API contract (same response shape, same `estimateId` and storage).
- Falling back to the current rule-based total if the AI service is unavailable or errors.
- Avoiding breaking promo/campaign/GST logic (those stay in Node; we only adjust the final fare number we display/store).

---

## Integration design

```mermaid
sequenceDiagram
  participant App
  participant Node as Node_fareEstimate
  participant Google as Google_API
  participant AI as FastAPI_AI
  participant DB as MongoDB_estimates

  App->>Node: POST /customer/fareEstimateAll
  Node->>Node: zones, cities, vehicle types, surge
  Node->>Google: distance/duration
  Google-->>Node: tripDistanceActual, tripTimeActual
  Node->>Node: calculateFinalPrice (rule-based total)
  Node->>AI: POST /predict/fare { distance_km, duration_min, base_fee } per vehicle
  AI-->>Node: predicted_fare (or error)
  alt AI success
    Node->>Node: Replace or blend total with predicted_fare
  else AI error
    Node->>Node: Keep rule-based total
  end
  Node->>Node: promo, campaign, genrateFinalResponce
  Node->>DB: storeEstimatesData
  Node-->>App: { data: finalResponceArr }
```



- **When to call AI:** After `calculateFinalPrice` and before `checkPromoCode` (or after promo/campaign, depending on whether you want ML to predict pre-discount or post-discount; recommended: **after calculateFinalPrice**, so we get one rule-based total and one ML total per vehicle, then apply promo/campaign on the chosen total).
- **What to send to FastAPI:** For each vehicle in `typeArray`: `distance_km` = `tripDistanceActual`, `duration_min` = `tripTimeActual`, `base_fee` = `vehicleRes.prices.baseFee`. Your FastAPI [FareRequest](d:\api\python\backendML\schemas.py) already matches this.
- **How to use the response:** Either **(A)** replace `vehicleRes.total` with `predicted_fare` (and then continue with promo/GST on that), or **(B)** blend: e.g. `vehicleRes.total = 0.7 * vehicleRes.total + 0.3 * predicted_fare` (or configurable weights). Option (A) is simpler and gives a “pure” ML estimate; (B) smooths rule-based and ML. Recommend starting with (A) and a feature flag so you can fall back to rule-only.
- **Failure handling:** If `FARE_AI_SERVICE_URL` is not set, or the HTTP request to FastAPI fails or returns 5xx, keep the existing `vehicleRes.total` (no change in behavior).

---

## Implementation plan

### 1. Node.js: config and HTTP client

- **Env:** Add `FARE_AI_SERVICE_URL` (e.g. `http://localhost:8000`). If unset, skip AI and use only rule-based fare.
- **HTTP:** Use `axios` or the existing `request` (or `fetch` on Node 18+) to call `POST ${FARE_AI_SERVICE_URL}/predict/fare` with body `{ distance_km, duration_min, base_fee }`. Set a short timeout (e.g. 2–3 s) so a slow AI does not block the estimate.

### 2. Node.js: call AI after calculateFinalPrice

- **Place:** In [postAll.js](d:\api\super-ride-nodejs-api\web\v1\router\customer\fareEstimate\postAll.js), add a new step **after** `calculateFinalPrice` and **before** `checkPromoCode`: e.g. `applyMlFareEstimate`.
- **Logic:**
  - If `FARE_AI_SERVICE_URL` is missing, resolve immediately (no AI).
  - Else, for each vehicle in `typeArray`, call FastAPI with:
    - `distance_km`: `tripDistanceActual` (ensure it’s in km; your code uses `tripDistanceActual = data.distance / distanceMetrics` where `distanceMetrics` is 1000 or 1680, so if 1680 it’s miles – convert to km for the model if needed).
    - `duration_min`: `tripTimeActual`.
    - `base_fee`: `vehicleRes.prices.baseFee`.
  - On success: set `vehicleRes.total = response.predicted_fare` (or blended value). Optionally set `vehicleRes.mlApplied = true` for debugging.
  - On error or timeout: leave `vehicleRes.total` unchanged.
- **Concurrency:** Call FastAPI in parallel for all vehicles (e.g. `Promise.all`) to avoid adding N round-trips in sequence.

### 3. Node.js: ensure numeric types and units

- In `distanceCalculation`, `tripDistanceActual` is in “distance matrix units” (km or miles depending on `pickupCityData.mileageMetric`). The ML model was trained on **km**. So when calling the AI, pass distance in km (convert from miles if your DB uses miles for that city).
- Ensure `tripTimeActual`, `vehicleRes.prices.baseFee`, and the payload to FastAPI are numbers, not strings.

### 4. Optional: batch endpoint in FastAPI

- Today the model accepts one request per vehicle, so you’d do one HTTP call per vehicle type. If you have many vehicle types, add a **batch** endpoint in the FastAPI app, e.g. `POST /predict/fare/batch` with body `{ "requests": [ { "distance_km", "duration_min", "base_fee" }, ... ] }` and response `{ "predictions": [ predicted_fare, ... ] }`. Then Node sends one request per estimate call and maps results back to each vehicle. This is an optimization; not required for correctness.

### 5. Store and response shape

- **Estimates storage:** Continue calling `storeEstimatesData` and `genrateFinalResponce` as today. They use `vehicleRes.total` and the rest of `vehicleRes`; once you set `vehicleRes.total` from ML (or leave it rule-based on failure), stored estimates and the response will automatically reflect the chosen fare. No change to the response schema is required.
- **finalAmountString:** Currently built from `finalAmount` and a +30% range. Keep the same logic; it will now be based on the ML (or blended) total when AI was applied.

### 6. FastAPI (backendML): no change required

- [app.py](d:\api\python\backendML\app.py) already exposes `POST /predict/fare` with [FareRequest](d:\api\python\backendML\schemas.py) (`distance_km`, `duration_min`, `base_fee`) and [FareResponse](d:\api\python\backendML\schemas.py) (`predicted_fare`). Ensure the service is deployed and reachable from the Node server (e.g. same network or public URL), and that `fare_model.pkl` is loaded.

---

## Summary of changes


| Location                                                                                  | Change                                                                                                                                                                                                                                                          |
| ----------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Node env                                                                                  | Add `FARE_AI_SERVICE_URL` (optional).                                                                                                                                                                                                                           |
| [postAll.js](d:\api\super-ride-nodejs-api\web\v1\router\customer\fareEstimate\postAll.js) | New step `applyMlFareEstimate` after `calculateFinalPrice`: for each vehicle, call FastAPI with distance_km (in km), duration_min, base_fee; on success set (or blend) `vehicleRes.total`; on error keep rule-based total. Ensure units (km) and numeric types. |
| FastAPI (backendML)                                                                       | No change. Optional: add `POST /predict/fare/batch` to reduce round-trips.                                                                                                                                                                                      |


After this, the same app flow (calling the existing fare estimate API) will receive ML-based (or blended) prices when the AI service is available, and rule-based prices when it is not, with no change to the API contract or estimate storage.