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

## The race

Prediction: R7 should have only 1 Confirmed reservation, but because each request now waits
half a second between checking and saving, I expect **2** — a double booking.

What I got (`python hotel_booking.py --race`):

```
Maya and Omar both book R7 for 12-14 Nov at the same moment...
Maya: Accepted R101
Omar: Accepted R102
Confirmed reservations for R7 on 12-14 Nov: 2
Double booking! Both requests checked before either one saved.
```

Both requests ran `has_overlap()` while the store was still empty, so both got `False`, and
then each one called `save()` trusting its old answer — R7 got two Confirmed bookings and R3 broke.
The problem sits in the gap between `self.store.has_overlap(room, stay)` (the check) and
`self.store.save(reservation)` (the act) in `reserve()`: a race condition, "check, then act".

# P04 design notes

## Refactoring

Refactoring changes how the code is organised (names, files, which class depends on which)
while keeping exactly what the app does for the guest.

Must stay the same:
- the tests from Step 2 — all 6 still pass after every move;
- the demo output — the same nine lines as in P03;
- the race demo — still "Double booking!" (refactoring does not fix bugs; P09 does).

## What our code breaks

- BookingService asks for exactly ReservationStore (D: dependency inversion).
  In P07 we would have to edit BookingService just to use a database.
- BookingService asks for exactly EmailSender (D and O: open/closed). To add SMS confirmations
  I would have to open BookingService and change its constructor and `reserve()`, and a test can
  never make the email fail, so I cannot prove a failed email keeps the booking.
- All the classes live in one file, `hotel_booking.py` (S: single responsibility) — every change,
  whatever it is about, touches the same file.
- Noted, not fixed: the demo pause `time.sleep(self.slow_step_seconds)` sits inside `reserve()`.
  It stays on purpose so the race can still be shown; it goes when the database arrives.

## Proof

- Tests: `python -m unittest -v` → **6 passed**, and no test body changed (only `new_service()` and the import line).
- Demo: `python main.py` prints **the same nine lines** as P03 — I compared it with the P03 program
  (`git show p03-done:hotel-booking/hotel_booking.py`) using `diff`, and there was no difference.
- Race: `python main.py --race` **still double-books** (Maya R101 and Omar R102 for R7, 12–14 Nov).
  Correct for today: a refactoring does not fix bugs.

# P06 design notes

## Before

- Tests: `python -m unittest -v` → 8 passed.
- Demo: `python main.py` → the same nine lines as P03/P04 (last line: "Confirmation emails sent: 2").
- Race: `python main.py --race` → still "Double booking!" (R101 and R102 for R7).

## Modules

| Module | Public contract (others may use) | Internal code (only the module, the wiring and the tests) |
|---|---|---|
| Rooms | `Room`, the room catalog promise `RoomCatalog` | `InMemoryRoomCatalog` |
| Reservations | `BookingService`, `BookingResult`, `Reservation`, `DateRange`, `Guest`, `ReservationStatus`, the store promise `ReservationStore` | `InMemoryReservationStore` |
| Payments | `PaymentStatus`, the payment service promise `PaymentService` | `SimulatedPaymentService` |
| Notifications | `Confirmation`, the notification sender promise `NotificationSender` | `EmailNotificationSender`, `SmsNotificationSender` |

In Python a module is a package (a folder with `__init__.py`); its `__init__.py` is the public
contract and `internal.py` holds the internal classes.

Note: the `notifications/` folder is created in Step 3, in the same move that deletes the old
`hotel_booking/notifications.py` — a folder and a file with the same name cannot live side by
side (Python would import the folder and silently ignore the file).

## Architecture rules

Checked by import-linter (`pyproject.toml`, run `lint-imports`):

1. Reservations uses only the public contracts of other modules — e.g. it may use
   `NotificationSender`, never `EmailNotificationSender`.
2. Rooms does not depend on any other module — it knows nothing about reservations, money or messages.
3. Payments and Notifications do not depend on Reservations — arrows point one way, so no dependency circle.

Result: 8 tests OK, then `Contracts: 3 kept, 0 broken.`

## Broken on purpose

Rule 1 ("Reservations uses only the public contracts of other modules") failed when I added
`from hotel_booking.notifications.internal import EmailNotificationSender` to
`reservations/booking.py`. The message named the exact line:
`hotel_booking.reservations.booking -> hotel_booking.notifications.internal (l.8)`,
`Contracts: 2 kept, 1 broken.` The 8 behaviour tests stayed green — only the architecture check
can see this kind of problem. I removed the line and all checks were green again.

## After

- Tests: 8 passed, plus `lint-imports` → `Contracts: 3 kept, 0 broken.` (11 green checks).
- Demo: the same nine lines — `diff` against the P03 program shows no difference.
- Race: still "Double booking!" (P09 fixes it). Same as "Before".

# P07 design notes

Before: 8 tests and `Contracts: 3 kept, 0 broken.` (P06 checks green).

## API decisions

- **Order of the free rooms:** by the room number as text, so "R10" comes before "R7" (letter by
  letter: "1" < "7"). `after` compares text the same way, so every client knows what "the next page" means.
- **Which key a client compares:** `title` (e.g. `Unavailable`). `detail` is a sentence for people
  and may change any time.
- **Room type:** not a fixed list in the API — it is catalog data from the `rooms` table (Standard,
  Deluxe…), so a new room type needs no API change.

Contract check: `docs/openapi.yaml` validated as OpenAPI 3.1 with `openapi-spec-validator`
(3 paths, no errors) instead of the Swagger web editor.

## API tests

(`test_api.py`, FastAPI TestClient, list store — no server and no database needed)

- Search: `GET /rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14` → 200 and the exact body with R7 and R8, `next: null`.
- Book, then book again: POST Maya R7 12–14 → 201 `{"id":"R101",…}`; POST Omar R7 13–15 → 409 `Unavailable`.
- Wrong dates: POST with checkOut = checkIn → 400 `InvalidDates` as `application/problem+json`.
- Cancel twice: DELETE /reservations/R101 → 204, then 404 `NotFound`.

Result: `Ran 12 tests … OK` and `Contracts: 3 kept` (15 green). When I changed the expected 409 to
201 the second test failed (`AssertionError: 201 != 409`), so the test really checks the status; changed back.

## The database (Step 2)

`docker-compose.yml` runs PostgreSQL 18 (database/user/password `hotel`, port 5432) and runs
`db/init.sql` once: two tables, one per module (`rooms` for Rooms, `reservations` for
Reservations), no foreign key between them, R7 and R8 inserted.

**How I ran it:** Docker Desktop was not installed on my laptop yet (and the C: drive was full), so
for these checks I ran a **local PostgreSQL 18.4** (the official Windows binaries, unzipped on D:)
set up exactly like the compose file: same version, database, user, password and port, and the
same `db/init.sql`. The app cannot tell the difference — it only connects to `localhost:5432`.
Once Docker is installed, `docker compose up -d` replaces it with no code change.

Checks (psql):
- `SELECT * FROM rooms;` → R7 Standard, R8 Deluxe (2 rows).
- A second `R101` → `ERROR: duplicate key value violates unique constraint "reservations_pkey"`.
- A 15–15 Nov stay → `ERROR: new row … violates check constraint "reservations_check"`.

The database keeps those two rules by itself. The booking rule (no overlapping Confirmed stays)
is still checked by BookingService — P09 moves it into the database.

## After

- Checks: 12 tests OK (8 behaviour + 4 API) and `Contracts: 3 kept, 0 broken.` → 15 green.
- The seven API requests against PostgreSQL: all exactly as expected (`docs/api-check.md`).
- Restart check: Maya's R102 is still there after stopping and starting the app — the app keeps no
  state between requests; PostgreSQL does. `--demo` prints the same nine lines; `--race` still
  double-books (P09).

# P08 design notes

## Measuring (Step 1)

`GET /stats` shows four counters (searches, databaseQueries, cacheHits, cacheMisses). The
`CountingReservationStore` wraps the real store and adds 1 for every call — the decorator idea from
P04, so BookingService does not change. Each search asks the store once per room, so 1,000 searches
= 2,000 database queries with our 2 rooms (it would be 40,000 with the 40 rooms of `capacity.md`).

## Re-checked on Docker (10 December 2026)

Docker Desktop is installed now (engine 29.10.1, WSL 2). `docker compose up -d` started the
`postgres:18` container with `db/init.sql`: rooms R7 and R8. I ran `docs/api-check.md` again on
it: the same 200, 201, 409, 400, 200, 204, 404, then 201 R102, and after a restart R7 is still
booked; the table holds R101 Cancelled and R102 Confirmed — identical to the local run. From now
on everything runs on Docker, as the course does.

## After (P08)

- 14 tests (8 booking + 6 API) and `Contracts: 3 kept, 0 broken.` → 17 green.
- 1,000 searches: 2,000 → 2 database queries; a stale result seen and fixed by invalidation;
  hot key and next bottleneck written down; ADR-002 records the cache policy.

# P09 design notes

## The double booking, over HTTP (Step 1)

Reservation ids now come from the PostgreSQL sequence `reservation_ids` (`next_reservation_id()` in the store),
because counting the rows was a second race: two requests that counted before either saved both got R101.

App started with `HOTEL_SLOW_STEP=1` (a 1-second pause between the check and the save), fresh database,
then `python tools/race_http.py`:

```text
Two bookings for R7, 2026-11-12 to 2026-11-14, sent at the same moment.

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

The pause only makes the gap easy to hit. Without it the gap is still there, a few microseconds wide.

## A lock inside the app (Step 3)

The store contract now promises: `save` raises `OverlapRejected` if the reservation would overlap a
Confirmed one, and `reserve()` turns that into Unavailable. The list store keeps the promise by
checking and appending while holding its `threading.Lock`. `python main.py --race` (list store, one
process) now prints `Maya: Accepted R101`, `Omar: Unavailable`, "Only one guest has R7."

## After (P09)

16 tests + 3 contracts green. `--race` → only one guest has R7. Race tool with one and with two
instances → one 201, one 409, one Confirmed row. Direct psql INSERT refused by
`reservations_no_overlap`. Details in `interleaving.md`, decision in `adr-003-booking-concurrency.md`.

# P10 design notes

Before: 16 tests + 3 contracts green (P09).

## Choosing a concurrency model (Step 7)

What the work is: one confirmation email per booking; **nobody waits for it**; it is one stage;
the only shared state is the queue itself.

- **Actor per room** — rejected: it would serialise a room's bookings in memory and move the booking
  rule out of the database, which ADR-003 just decided against; far bigger than an email needs.
- **Reactive pipeline** — rejected: built-in backpressure pays off with many stages; there is one stage.
- **Fork–join / parallel streams** — rejected: they split one job into parts and wait for all of them;
  nobody waits for this email, and it is not a part of the booking.
- **Structured concurrency** — rejected: it makes a task end with the scope that started it; the whole
  point here is that the email outlives the request.
- **Software transactional memory** — rejected: it composes changes to shared in-memory state; there is
  no shared state to compose — the queue is the only shared thing and it is already thread-safe.
- **Kept: one bounded queue with a worker** — the simplest shape that has a limit: the request hands
  the job over and returns, the worker sends at its own pace, and the bound refuses (and counts)
  work beyond what it can promise.
- **What it still cannot do:** survive a killed process — queued emails live only in memory
  (that needs a transactional outbox).

## After (P10)

19 tests + 3 contracts green. Bookings answer in milliseconds with a 1-second mail server; a burst is
bounded (30 bookings → 11 emails accepted, 19 refused and counted); a polite stop drains the queue.

# P11 design notes

## The bug (Step 1)

A client cannot tell a lost request from a lost reply: after a timeout it does not know whether
the booking happened. If it retries, today's app answers the retry with **409 Unavailable — for
the guest's own room** (I saw this for real in P08 when Redis was stopped: Omar's booking was saved,
his reply never came, and his retry got 409). The new test
`test_the_same_key_twice_makes_one_booking_and_returns_the_same_id` sends the same booking twice
with `Idempotency-Key: k-7f3a` and asserts two identical 201s and one reservation. Today it fails:
`AssertionError: 201 != 409`.

## Claim the key with the booking (Step 3)

`POST /reservations` reads the optional `Idempotency-Key` header (no header = exactly P10). With a
key, the unit of work — one session, one transaction — first INSERTs the key with the request hash
(`md5("guestName|guestEmail|room|checkIn|checkOut")`), then books, then stores the reservation id on
the key row, then commits. A refused booking releases its key. Both stores share the session, so a
crash midway leaves neither the key nor the booking. On PostgreSQL the first request gave 201 R101
and wrote `k-7f3a → R101`; the repeat now fails on the primary key (`UniqueViolation`, 500)
instead of booking — Step 4 turns that into an answer.

## Answer the retry (Step 4)

The duplicate-key error (SQLSTATE `23505`, and nothing broader) is now the signal "this is a
retry": the store rolls back to its savepoint, reads the stored `request_hash` and
`reservation_id`, and the endpoint answers 201 with the first booking instead of booking again.
The Step 1 test passes. On PostgreSQL, the same keyed request three times:

```text
{"id":"R101","status":"Confirmed","notificationFailed":false}  [201]
{"id":"R101","status":"Confirmed","notificationFailed":false}  [201]
{"id":"R101","status":"Confirmed","notificationFailed":false}  [201]
```

One row in `reservations` (R101). Without a key the old behaviour stays: 409.

## The same key, a different request (Step 5)

After the duplicate key, the stored `request_hash` is compared with the new request's hash.
Same → a genuine retry, answered with the first booking. Different → `422 IdempotencyKeyReused`
("This key was used for a different request"): the server reports a client bug instead of guessing.
On PostgreSQL: k-7f3a for Maya/R7 → 201 R101; the same key for R8 → 422. New test, and
`docs/openapi.yaml` 1.3.0 documents the optional `Idempotency-Key` header and the 422.
21 tests + 3 contracts green.

## Retry without a storm (Step 6)

`hotel_booking/api_retry.py`: `with_backoff(operation, deadline_ms)` retries with
- **backoff** — the ceiling starts at 100 ms and doubles to a cap of 3200 ms;
- **full jitter** — each wait is random between 0 and the ceiling, so clients that failed together
  do not all come back together and re-create the overload;
- **a deadline** — measured on a clock started before the first attempt (attempts count, not just
  waits); it stops when the next wait would end past the deadline and re-raises the last failure.

Test: an always-failing operation with a 1000 ms deadline makes 4 attempts (waits 100+200+400) and
stops; when each attempt itself takes 300 ms, it makes 3. Retrying a booking is safe only because the
client sends the **same Idempotency-Key** on every attempt.

**Two retries at the same moment** (PostgreSQL, `HOTEL_SLOW_STEP=1`, the second sent 0.3 s after
the first with the same key):

```text
{"id":"R101","status":"Confirmed","notificationFailed":false}  [201] first,  took 1.037608s
{"id":"R101","status":"Confirmed","notificationFailed":false}  [201] second, took 0.678383s
```

The second request waited on the first one's key row (primary-key lock) until it committed, then
answered with the same R101; one reservation. My in-memory test store did not wait — a simultaneous
second claim would have answered with an empty id — so it now waits on a `threading.Condition`
while the first booking is in progress, and a fourth test covers it. 23 tests + 3 contracts green.

## After (P11)

23 tests + 3 contracts green. A keyed booking sent three times → one reservation, same id; the
same key on a different request → 422; two same-key requests at once → one booking. ADR-005.

# P12 design notes

## The replica (Step 1)

`docker-compose.yml` gains `replica`: a second `postgres:18` on port 5433 that, on its first start,
copies the whole database with `pg_basebackup` and then follows every change the primary streams.
`db/pg_hba.conf` lets it in (`host replication hotel all scram-sha-256`); `db/init.sql` creates the
replication slot `replica`, so the primary keeps changes a stopped replica has not received yet
(at most 1 GB, `max_slot_wal_keep_size`). The three checks:

```text
 client_addr |   state   | sync_state 
-------------+-----------+------------
 172.18.0.4  | streaming | async
(1 row)

 pg_is_in_recovery 
-------------------
 t
(1 row)

ERROR:  cannot execute INSERT in a read-only transaction
```

## The empty refresh (Step 3)

`GET /reservations/{id}` (the booking page) and the search's cache miss now read the replica
(`HOTEL_REPLICA_PORT`, 5433), with `Hotel-Read-From` saying which database answered; if the replica
cannot be reached the read falls back to the primary. With the replica's replay paused:

```text
> pause the replica's replay

> book Maya R7
HTTP/1.1 201 Created
{"id":"R101","status":"Confirmed","notificationFailed":false}
> her refresh
HTTP/1.1 404 Not Found
hotel-read-from: replica
{"title":"NotFound","status":404,"detail":"There is no reservation R101."}
> resume the replica

HTTP/1.1 200 OK
hotel-read-from: replica
{"id":"R101","room":"R7","checkIn":"2026-11-12","checkOut":"2026-11-14","status":"Confirmed"}
```

**Why the refresh said 404 when the booking existed:** the booking was written to the primary and
committed; the replica had not applied that change yet (its replay was paused — normally it is
milliseconds behind, see `replica-lag.md`), and the page read the replica. The test
`test_a_guest_sees_her_own_booking_while_the_replica_is_behind` fails the same way (404) — Step 4 fixes it.

## Her own reads go to the primary (Step 4)

After a 201 (booking) or 204 (cancel) the answer sets the cookie `hotel-wrote-at` (the time of the
write, 5 s, `HttpOnly`, `SameSite=lax`). While a request carries a cookie younger than the window
(`HOTEL_READ_YOUR_WRITES_SECONDS`, 5 s — far longer than the lag measured in `replica-lag.md`), its
reads (booking page and search) go to the primary; everybody else reads the replica. The note lives
on the guest's side, so it works whichever app instance answers. A cookie the server cannot read
is ignored — the worst a forged one can do is send its own reads to the primary.

Real run, replica replay paused, curl keeping the cookie like a browser:

```text
(replica replay paused)
> Maya books R8, curl keeps the cookie
HTTP/1.1 201 Created
set-cookie: hotel-wrote-at=1796876419421; HttpOnly; Max-Age=5; Path=/; SameSite=lax
{"id":"R101","status":"Confirmed","notificationFailed":false}
> Maya's refresh, sending the cookie back
HTTP/1.1 200 OK
hotel-read-from: primary
{"id":"R101","room":"R8","checkIn":"2026-11-12","checkOut":"2026-11-14","status":"Confirmed"}
> anybody else (no cookie)
HTTP/1.1 404 Not Found
hotel-read-from: replica
{"title":"NotFound","status":404,"detail":"There is no reservation R101."}
> Maya again, 6 s later (cookie expired)
HTTP/1.1 404 Not Found
hotel-read-from: replica
{"title":"NotFound","status":404,"detail":"There is no reservation R101."}
(replica resumed)
```

Two new tests (nobody else reads the primary; the window ends after 5 s, using a test clock).
27 tests + 3 contracts green. Contract 1.4.0: `GET /reservations/{id}`, `Hotel-Read-From`, the cookie.

## After (P12)

27 tests + 3 contracts green. The replica streams asynchronously; the booking page and cache misses
read it, a guest's own reads go to the primary for 5 s after she writes, and reads fall back to the
primary if the replica is down. ADR-006.

# P12b design notes

## The payments database (Step 1)

A second PostgreSQL on port 5434. It is not a copy like the replica: it has its own tables (`accounts`,
`payments`) and commits on its own. `max_prepared_transactions` is 10 on all three servers, because the
default 0 refuses `PREPARE TRANSACTION`; the replica needs it too or it stops replaying.
The `decisions` table is the coordinator's notebook. The rule for reading it: **commit** means finish
both, **no row** means nobody was told to commit, so undoing both is safe.

## Every answer of a booking, and what it leaves (Step 3)

Checked with curl on the real databases: Nora R8 201 (R101), Ali R7 402 (he has 100, two nights cost
240), payments stopped 503 in 0.3 s, payments started again 201 (R104).

| Answer | Hotel database | Payments database |
|---|---|---|
| 201 | the reservation, and `decisions`: commit | the payment row, the money taken |
| 402 DepositDeclined | nothing | nothing |
| 409 Unavailable | nothing | nothing: the deposit is rolled back with the booking |
| 503 NotBooked, payments did not answer | nothing | nothing |
| 503 NotBooked, a database could not promise | `decisions`: abort, the promise undone | nothing |

R102 and R103 were never used: a sequence does not give a number back when the booking is refused.
The coordinator has two small connection pools of its own, because `COMMIT PREPARED` cannot run inside a
transaction and must not wait for a connection that a request is holding.
