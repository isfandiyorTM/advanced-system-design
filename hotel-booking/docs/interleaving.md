# The interleaving that double-books R7

## What I ran

App with `HOTEL_SLOW_STEP=1`, fresh database, `python tools/race_http.py`:

```text
Two bookings for R7, 2026-11-12 to 2026-11-14, sent at the same moment.

Maya -> 201 Created   {"id":"R101","status":"Confirmed","notificationFailed":false}
Omar -> 201 Created   {"id":"R102","status":"Confirmed","notificationFailed":false}

Confirmed reservations for R7 on 12-14 Nov: 2
DOUBLE BOOKED: the room has two confirmed reservations for the same nights.
```

## The two requests, in time order

Each request is its own HTTP request, its own database connection and its own transaction.

| # | Maya's request | Omar's request | What the database holds |
|---|---|---|---|
| 1 | `BEGIN` | | no confirmed reservation for R7 |
| 2 | `SELECT EXISTS (… R7, Confirmed, overlapping 12–14 Nov)` → false | | unchanged |
| 3 | *(sleeps 1 s: HOTEL_SLOW_STEP)* | `BEGIN` (0.5 s later) | unchanged |
| 4 | | `SELECT EXISTS (…)` → false | unchanged: Maya has inserted nothing yet |
| 5 | `nextval` → 101, `INSERT R101` | | R101 exists, uncommitted and invisible to Omar |
| 6 | | `nextval` → 102, `INSERT R102` | both rows exist, each invisible to the other |
| 7 | `COMMIT` → 201 | | R101 is now visible to everyone |
| 8 | | `COMMIT` → 201 | R101 and R102 are both Confirmed for the same nights |

Every statement did exactly what it was asked. The bug is the gap between row 2 (the check) and
row 5 (the save): Omar's check ran inside it.

## Which anomaly this is

- **Name:** write skew — both transactions read the same *set* of rows (the confirmed reservations
  overlapping the stay), both found it empty, and then each inserted a *different* new row.
  It is not a lost update: nobody overwrote anybody's row.
- **Why Repeatable Read does not stop it:** Repeatable Read promises that a row you read does not
  change under you. No row either request read ever changed — the set was empty and both inserts
  were new rows. (Serializable would notice the pattern and abort one of them.)
- **Why `SELECT … FOR UPDATE` on the reservations does not help:** at check time there is no
  overlapping reservation yet, so the query returns no rows and locks nothing. You cannot lock a row
  that does not exist yet.

## The four repairs, and what each one cost

| Repair | Stopped it? | What it cost |
|---|---|---|
| In-process lock | (after Step 4) | Almost nothing: one lock held for a check and an append. |
