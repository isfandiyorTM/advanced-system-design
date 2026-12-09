# P03 design notes

## Why design before code

Low-level design decides which classes the program has, what data each class keeps, which
methods it has, and which class calls which — before any code is typed. For example, it gives
the "do two stays share a night?" rule one home, `DateRange.overlaps()`, so the website and the
reception desk both call the same method instead of each keeping its own copy of the if-check.
A change in a diagram is cheap; the same change in finished code is expensive.

## Where the methods live

- `cancel()` lives in **Reservation**, because cancelling only changes the reservation's own
  status (Confirmed → Cancelled). Nothing is deleted, so the history stays.
- `has_overlap(room, stay)` lives in **ReservationStore**, because only the store can see all
  the reservations at once. Each reservation answers for itself with `blocks(room, stay)`, and the
  store asks every one of them.

## Activity traces

Maya already has R7 for 12–14 November.

1. **Omar, R7, 13–15 November.** Check-out after check-in? **Yes** (15 > 13). A Confirmed booking
   shares a night? **Yes** — the night of the 13th is Maya's. → ends at **Unavailable**, nothing saved.
2. **Nora, R7, 14–16 November.** Check-out after check-in? **Yes**. A Confirmed booking shares a
   night? **No** — Maya leaves on the morning of the 14th, Nora needs the 14th and 15th.
   → Save as Confirmed → send the email → ends at **Accepted R102**.
3. **Omar, R8, 15–15 November.** Check-out after check-in? **No** (15 is not after 15).
   → ends at **InvalidDates**, nothing saved. The second question is never asked.

## Prediction

Before running: Nora's request (R7, 14–16 November) will be **Accepted with id R102**. Maya's
R101 ends on the 14th, so they share no night, and R102 is the next id because one reservation
(R101) is already in the store. Omar's rejected request saves nothing, so it does not use up an id.
