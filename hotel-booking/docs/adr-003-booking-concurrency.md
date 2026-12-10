# ADR-003: Protect the booking rule in the database

- Status: accepted
- Date: 2026-12-10
- Extends ADR-001 (the modular monolith) and ADR-002 (the cache).

## Context

The booking rule is: a room never has two Confirmed reservations covering the same night. Until
now it lived only in `BookingService.reserve`, which checks for an overlap and then saves. With one
request at a time it holds. With two at the same moment it does not: both read "no clash", both
insert, both commit, and the room is double-booked. `tools/race_http.py` reproduces it every run,
with one app instance and with two, and `docs/interleaving.md` has the statement-by-statement trace.

The anomaly is **write skew**, so Repeatable Read does not stop it, and `SELECT … FOR UPDATE` on
the reservations does not stop it either: at check time there is no overlapping row to lock.

## Decision

Enforce the rule in PostgreSQL with an exclusion constraint (in `db/init.sql`):

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE reservations
    ADD CONSTRAINT reservations_no_overlap
    EXCLUDE USING gist (
        room WITH =,
        daterange(check_in, check_out, '[)') WITH &&
    ) WHERE (status = 'Confirmed');
```

Keep the pre-check in `BookingService.reserve`: it answers the ordinary case with a readable
`409 Unavailable`; the constraint is what makes the rule true. When the constraint fires, the
PostgreSQL store raises `OverlapRejected` (recognised by the constraint's name, inside a SAVEPOINT)
and the service answers the same `409`, so a guest never sees a database error.

## Alternatives considered

**An in-process lock.** Check-then-save under a `threading.Lock`. Correct with one instance
(`main.py --race`: one Accepted, one Unavailable) and worthless with two: a second process has its
own lock. Measured in Step 4: two instances, both 201, R7 double-booked again. Rejected:
`docs/capacity.md` already assumes we can add instances.

**`SELECT … FOR UPDATE` on a guard row.** One row per room in `room_booking_guard`, locked at the
start of every booking. Correct — and the repair to reach for when a rule is too complicated for a
constraint. Measured: **the losing booking waited 0.90 s** for a room it was never going to get.
Rejected here because it serialises every booking for a room for as long as each transaction lasts,
and needs a guard row for every room forever, including rooms added later.

**Optimistic version checking.** The same guard row with a `version`, updated with
`WHERE version = <what I read>`; no match means someone booked first, so retry. Measured: **nobody
waited; the loser did its work twice**. Better than a lock when clashes are rare (a hotel).
Rejected because every write path must remember to do it — one forgotten path and the rule is gone.

**Serializable isolation.** Correct with no schema change. Rejected for now: every transaction in
the app would have to catch serialization failures and retry, a bigger change than this one rule needs.

## Consequences

- The rule is now true whichever code path writes a reservation — checked: a direct `psql` INSERT
  was refused with `conflicting key value violates exclusion constraint "reservations_no_overlap"`.
- A booking can now fail inside `save` with a constraint violation that the app must map to `409`.
  Two tests cover it: a concurrent race gives exactly one 201 and one 409, and `save` refuses an
  overlap even with the pre-check bypassed.
- The constraint only covers a rule inside the `reservations` table. A rule that spans tables
  needs one of the rejected alternatives.
- Writing a reservation also maintains a GiST index, so writes are slightly more expensive. At the
  capacity in `docs/capacity.md` (about 20 bookings a day) this does not matter.
- `db/init.sql` and the running database must both be changed, because `init.sql` runs only when
  the database is created.
- **The constraint would not switch on** while R7 already had two overlapping Confirmed
  reservations (left by Step 4). I had to cancel R102 before the `ALTER TABLE` would run. Any future
  constraint on live data needs the same clean-up step.

## When to revisit

- When a second rule needs protecting that does not fit in one table.
- When bookings become frequent enough for the GiST index writes to show up in a measurement.
- When reservations are written from more than one service: then the constraint is the only
  thing holding the rule.
