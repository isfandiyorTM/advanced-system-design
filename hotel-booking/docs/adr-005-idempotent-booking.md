# ADR-005: A booking can be retried safely

## Status
Accepted, 10 December 2026 (P11). Builds on ADR-003 (the exclusion constraint).

## Context
A client that gets no reply cannot tell whether its booking was made. Three cases look identical
from outside: the request was lost, the server crashed before COMMIT, or the booking committed and
the **reply** was lost. Only the third leaves a reservation, and nothing the client can see says
which happened. Retrying blindly is right twice and wrong once: in the third case P09's exclusion
constraint refuses the retry with 409 — the room is booked, by the same guest. She is told her own
room is taken. (I saw exactly this in P08 with Redis stopped: Omar's booking was saved, his reply
timed out, his retry got 409.)

## Decision
- A client may send an **`Idempotency-Key`** header with `POST /reservations`. It is generated once
  when the guest taps Book and sent **unchanged on every attempt** at that booking. No header =
  the old behaviour.
- The server **claims the key and makes the booking in one transaction**: INSERT the key (with
  `md5(guestName|guestEmail|room|checkIn|checkOut)`), book, store the reservation id on the key,
  COMMIT. A refused booking releases its key.
- The key is the primary key of `idempotency_keys`, so a repeat collides there (SQLSTATE 23505,
  caught inside a savepoint). Then:
  - the stored hash matches → **201 with the reservation already made** (same id);
  - the hash differs → **422 IdempotencyKeyReused**.
- Two requests with the same key at the same moment cannot both book: the second INSERT waits for
  the first transaction, then finds the key taken (measured: the second waited, then got R101).
- The repeat answers with the stored reservation id and a successful status; it does not replay the
  first answer byte for byte. If the reservation was cancelled in between, the repeat still says
  Confirmed — GET/DELETE is how a client learns the current state.
- Clients retry with **exponential backoff** (100 ms doubling to a 3200 ms cap), **full jitter**,
  and stop at their **deadline** (`hotel_booking/api_retry.py`).

## Consequences
- A retry after a lost reply gets the booking the first attempt made, so the guest is never told her
  own room is taken, and the client does not have to work out what happened.
- It costs a table, a row per booking attempt, and a **cleanup job**: keys should be deleted after
  24 hours — longer than any client keeps retrying. **A key deleted too early turns a retry back
  into a new booking.** (The cleanup job is not built yet.)
- The guarantee covers only what happens inside one database. If a step calls a payment provider,
  no transaction spans both; the attempt would have to be recorded before the call and completed after.
- It does not replace the exclusion constraint. That stops two bookings of one room for the same
  nights; this makes a repeated request get the answer the first one got. Both are needed.

## Rejected
- **"Just check whether a matching booking already exists" before retrying:** the check travels
  over the same network that just failed, and "a booking like this" is not well defined — a guest
  may genuinely want two similar bookings.
- **Making the client ask the server before retrying:** it has nobody reliable to ask — that is the
  situation that started this.
- **Retrying immediately, in a tight loop:** many clients that failed together come back together
  and re-create the overload; hence backoff + jitter + a deadline.
