# P07 Step 5 — the three endpoints checked with curl.exe (list store, before PostgreSQL)

Run on 9 December 2026 against `python main.py` (http://localhost:5080).

| # | Request | Status | Body |
|---|---|---|---|
| 1 | `GET /rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14` | 200 | `{"checkIn":"2026-11-12","checkOut":"2026-11-14","rooms":[{"number":"R7","type":"Standard"},{"number":"R8","type":"Deluxe"}],"next":null}` |
| 2 | `POST /reservations` with `maya-r7.json` | 201 | `{"id":"R101","status":"Confirmed","notificationFailed":false}` |
| 3 | `POST /reservations` with `maya-r7.json` again | 409 | `{"title":"Unavailable","status":409,"detail":"The room is booked for at least one night of this stay."}` |
| 4 | `DELETE /reservations/R101` | 204 | (no body) |
| 5 | `DELETE /reservations/R101` again | 404 | `{"title":"NotFound","status":404,"detail":"There is no confirmed reservation R101."}` |
| 6 | `GET /rooms/availability?…&limit=1` | 200 | `{…"rooms":[{"number":"R7","type":"Standard"}],"next":"R7"}` |
| 7 | `POST /reservations` with `omar-r8.json` (15–15 Nov) | 400 | `{"title":"InvalidDates","status":400,"detail":"checkOut must be after checkIn."}` |

Command form: `curl.exe -s -w "\n%{http_code}\n" -X POST -H "Content-Type: application/json" --data "@docs/requests/maya-r7.json" http://localhost:5080/reservations`
