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
| In-process lock | With one instance, yes. With two, **no**. | Almost nothing: one lock held for a check and an append. But it lives in one process: a second copy of the app has its own lock, and the real app (PostgreSQL store) never passes through it at all. |

**Where must a rule live if several processes must obey it?** In the one thing they all share and
every write passes through: the database.

## Step 4: two instances, one database

App on 5080 and a second copy on 5081 (`HOTEL_PORT=5081`), both with `HOTEL_SLOW_STEP=1`,
`python tools/race_http.py http://localhost:5081`:

```text
Two bookings for R7, 2026-11-12 to 2026-11-14, sent at the same moment.
Maya -> http://localhost:5080   Omar -> http://localhost:5081

Maya -> 201 Created   {"id":"R101","status":"Confirmed","notificationFailed":false}
Omar -> 201 Created   {"id":"R102","status":"Confirmed","notificationFailed":false}

Confirmed reservations for R7 on 12-14 Nov: 2
DOUBLE BOOKED: the room has two confirmed reservations for the same nights.
```

```text
  id  | room |  check_in  | check_out  |  status   
------+------+------------+------------+-----------
 R101 | R7   | 2026-11-12 | 2026-11-14 | Confirmed
 R102 | R7   | 2026-11-12 | 2026-11-14 | Confirmed
(2 rows)

```

Not one line of code changed — there are simply two processes now.
