# In-app fare formula (Node)

Matches `calculateFinalPrice` in `postAll.js`:

1. **Charged time (minutes):** `tripTime = max(0, tripTimeActual - freeMinutes)`
2. **Time fee:** `tripTimeFee = tripTime * timeFee` (price per minute)
3. **Charged distance (km):** `tripDistance = max(0, tripDistanceActual - freeDistance)` (e.g. first 2 km free)
4. **Distance fee:** `tripDistanceFee = tripDistance * mileagePrice` (price per km)
5. **Subtotal:** `subtotal = baseFee + tripTimeFee + tripDistanceFee + laterBookingAdvanceFee`
6. **Before GST/extras:** `totalBeforeExtras = max(subtotal, minFee)`
7. **Final total (what user sees):** `total = totalBeforeExtras + extraFeesTotal + GSTFee`

So the **estimate** (before extras/GST) is:

`fare = max(baseFee + tripTimeFee + tripDistanceFee, minFee)`

with `tripTimeFee` and `tripDistanceFee` computed from **charged** time and distance (after subtracting free minutes and free distance).

To train the ML model so its output matches the in-app estimate, train on **estimates_rides.finalAmount** (and prefer estimates in the clean step).
