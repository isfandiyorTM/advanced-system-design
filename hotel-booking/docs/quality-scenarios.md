# Quality scenarios

## Stakeholders

| Who | What they care about |
|---|---|
| Guest | Finds a free room quickly; never loses a booking |
| Receptionist | Never promises one room twice; can cancel at the desk |
| Hotel manager (domain expert) | Knows the rules; wants deposits and SMS soon |
| Development team | Can change one area without breaking the others |
| Email/SMS and payment providers | Outside systems that can be slow or down |

## S3 · Availability: a failed message keeps the booking

| Part | S3 |
|---|---|
| Source | The email provider |
| Stimulus | It stops answering |
| Environment | For 10 minutes, during normal bookings |
| Artifact | BookingService.reserve and the notification sender |
| Response | Every valid booking is still Accepted and saved; the failed message is reported |
| Measure | 0 lost bookings; every failed message is counted |
| Checked in | P04 (R6 test `test_a_failed_confirmation_keeps_the_booking`, done) and P10 |

## S1 · Performance: searching free rooms is fast

| Part | S1 |
|---|---|
| Source | 200 guests |
| Stimulus | They search free rooms for 12–14 Nov |
| Environment | Within one minute, normal load |
| Artifact | The free-room search, `BookingService.find_free_rooms` |
| Response | Every guest gets the correct free rooms |
| Measure | p95 response time ≤ 1 second (95 of every 100 searches answer within 1 s) |
| Checked in | P08 (cache), P23 (load test) |

## S2 · Data integrity: no double booking

| Part | S2 |
|---|---|
| Source | 100 pairs of guests |
| Stimulus | Each pair books the same room for the same nights at the same moment |
| Environment | Normal operation, requests overlapping in time |
| Artifact | `BookingService.reserve` and the reservation store |
| Response | Exactly one of each pair is Confirmed; the other gets Unavailable |
| Measure | 0 double bookings; exactly 100 Confirmed reservations |
| Checked in | P09 (today the race demo still breaks it) |

## S4 · Security: a guest sees only their own reservations

| Part | S4 |
|---|---|
| Source | A guest (or an attacker using a guest account) |
| Stimulus | Tries 100 times to read another guest's reservation, e.g. by guessing ids R101, R102 … |
| Environment | Normal operation, through the app's public interface |
| Artifact | Reservation lookup (view a booking, R5) |
| Response | The request is refused; the other guest's data is never returned |
| Measure | 0 reservations shown to the wrong guest out of 100 tries |
| Checked in | P21 |

## S5 · Modifiability: adding SMS confirmations is cheap

| Part | S5 |
|---|---|
| Source | The hotel manager |
| Stimulus | Asks for SMS confirmations as well as email |
| Environment | At development time |
| Artifact | The notification part of the code |
| Response | SMS is added as a new sender; BookingService is not edited |
| Measure | BookingService changed in 0 lines; at most 2 files change |
| Checked in | P04 (done: `SmsNotificationSender` + one test; `booking.py` untouched) |

## S6 · Sustainability: less energy for the same work

| Part | S6 |
|---|---|
| Source | The development team |
| Stimulus | Makes a change to the search (e.g. adds a cache) |
| Environment | The same 1,000 searches, run before and after the change, on the same server |
| Artifact | The free-room search and the database it reads |
| Response | The same correct answers, with less energy |
| Measure | At least 20% fewer watt-hours per 1,000 completed searches |
| Checked in | P08, P24 |
