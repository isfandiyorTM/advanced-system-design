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
| `SELECT … FOR UPDATE` on a guard row | Yes | **The loser waited 0.90 s** at its `FOR UPDATE` for a room it was never going to get. Every booking for a room queues behind the one in front, for as long as that transaction lasts (including any email or payment call inside it). |
| Optimistic version checking | Yes | **Nobody waited.** Both read `version = 0` without a lock; the loser's `UPDATE … WHERE version = 0` matched 0 rows, so it rolled back and **did its work a second time**. Cheap when clashes are rare (a hotel), wasteful when they are common. |
| Exclusion constraint (`reservations_no_overlap`) | **Yes — for every writer**, even a direct psql INSERT | Only covers a rule that fits inside one table; the refusal arrives as a constraint violation the app must turn into a readable 409; and it **would not switch on** until the double booking already in the table was cleaned up. |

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

## Step 5: `SELECT … FOR UPDATE` on a guard row

You cannot lock an overlapping reservation — at check time there is none. So lock a row that always
exists: `room_booking_guard`, one row per room (owned by Reservations, so Reservations still never
writes the `rooms` table of the Rooms module). Run with `python tools/guard_experiment.py lock`
(two real database sessions; Maya holds her transaction open for 1 s, Omar starts 0.1 s later):

```text
 0.01s  Maya  BEGIN
 0.01s  Maya  SELECT ... FOR UPDATE returned after waiting 0.00s: Maya holds the lock on R7
 0.01s  Maya  overlap check sees 0
 0.12s  Omar  BEGIN
 1.01s  Maya  INSERT R101
 1.02s  Maya  COMMIT, which releases the lock
 1.02s  Omar  SELECT ... FOR UPDATE returned after waiting 0.90s: Omar holds the lock on R7
 1.02s  Omar  overlap check sees 1
 1.02s  Omar  refuses: Unavailable (nothing inserted)
Confirmed reservations for R7 on 12-14 Nov: 1
```

## Step 6: optimistic version checking

The same guard row, without a lock: read the version, do the work, and claim the room with
`UPDATE room_booking_guard SET version = version + 1 WHERE room = 'R7' AND version = <what I read>`.
Only one such UPDATE can match; the other matches 0 rows — not an error, just a fact — and starts
again. `python tools/guard_experiment.py optimistic`:

```text
 0.02s  Maya  BEGIN (attempt 1)
 0.02s  Maya  reads version = 0   (a plain SELECT: no lock, no wait)
 0.02s  Maya  overlap check sees 0
 0.13s  Omar  BEGIN (attempt 1)
 0.13s  Omar  reads version = 0   (a plain SELECT: no lock, no wait)
 0.13s  Omar  overlap check sees 0
 0.13s  Omar  UPDATE ... WHERE version = 0 matched 1 row: Omar owns the claim
 0.13s  Omar  INSERT R102
 0.14s  Omar  COMMIT
 1.02s  Maya  UPDATE ... WHERE version = 0 matched 0 rows: somebody else booked first
 1.02s  Maya  ROLLBACK, then try again
 1.03s  Maya  BEGIN (attempt 2)
 1.03s  Maya  reads version = 1   (a plain SELECT: no lock, no wait)
 1.03s  Maya  overlap check sees 1
 1.03s  Maya  refuses: Unavailable (nothing inserted)
Confirmed reservations for R7 on 12-14 Nov: 1
```

| | `FOR UPDATE` (Step 5) | Version check (Step 6) |
|---|---|---|
| What the read does | Takes a lock; everybody else waits | Takes nothing; nobody waits |
| How the loser finds out | It doesn't lose — it waits, then sees the truth | Its UPDATE matches 0 rows at the end |
| Measured cost | Loser waited 0.90 s, did its work once | Nobody waited; loser did its work twice |
| Better when | Two guests often want the same room at once | They almost never do — a hotel |

Both repairs need **every** code path that books to remember to touch the guard row. One forgotten
path (an admin tool, a script) and the rule is gone again. That is what Step 7 fixes.

## Step 7: teach the database the rule

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;   -- lets one GiST index hold "room =" next to "dates &&"
ALTER TABLE reservations ADD CONSTRAINT reservations_no_overlap
    EXCLUDE USING gist (room WITH =, daterange(check_in, check_out, '[)') WITH &&)
    WHERE (status = 'Confirmed');
```

**It would not switch on over the dirty data** Step 4 had left (two Confirmed R7 rows):

```text
ERROR:  could not create exclusion constraint "reservations_no_overlap"
DETAIL:  Key (room, daterange(check_in, check_out, '[)'::text))=(R7, [2026-11-12,2026-11-14)) conflicts with key (room, daterange(check_in, check_out, '[)'::text))=(R7, [2026-11-12,2026-11-14)).
```

I cancelled R102 (`UPDATE reservations SET status = 'Cancelled' WHERE id = 'R102';` — a real hotel
would have to phone one of the two guests), and the same ALTER TABLE then printed `ALTER TABLE`.

**No code path can get round it** — a direct INSERT typed into psql, not through the app:

```text
ERROR:  conflicting key value violates exclusion constraint "reservations_no_overlap"
DETAIL:  Key (room, daterange(check_in, check_out, '[)'::text))=(R7, [2026-11-13,2026-11-15)) conflicts with existing key (room, daterange(check_in, check_out, '[)'::text))=(R7, [2026-11-12,2026-11-14)).
```

**The race, repaired**, on a fresh database built from the new `db/init.sql`, two instances:

```text
Two bookings for R7, 2026-11-12 to 2026-11-14, sent at the same moment.
Maya -> http://localhost:5080   Omar -> http://localhost:5081

Maya -> 201 Created   {"id":"R101","status":"Confirmed","notificationFailed":false}
Omar -> 409 Conflict  {"title":"Unavailable","status":409,"detail":"The room is booked for at least one night of this stay."}

Confirmed reservations for R7 on 12-14 Nov: 1
CORRECT: one booking was accepted and one was refused.
```

```text
  id  | room |  check_in  | check_out  |  status   
------+------+------------+------------+-----------
 R101 | R7   | 2026-11-12 | 2026-11-14 | Confirmed
(1 row)

```

The pre-check in `reserve()` stays: it answers the ordinary case with a readable 409. The constraint
is what makes the rule true when two requests check at the same moment. The PostgreSQL store
recognises this one violation by its constraint name and raises `OverlapRejected` (inside a
SAVEPOINT, so the request's transaction is not poisoned); any other database error is re-raised,
because answering "room taken" to a duplicate id would hide a real bug.
