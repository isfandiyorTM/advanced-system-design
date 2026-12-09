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
