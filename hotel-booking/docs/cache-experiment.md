# Cache experiment: the free-room search

PostgreSQL is the source of truth. Redis keeps copies of search answers for 30 seconds.

## Measurements

1,000 searches for 12–14 Nov, one after another, with the measurement tool (`python tools/measure.py`).
Times from my laptop (Windows 11, PostgreSQL 18 and Redis in Docker Desktop); yours will differ.

| Run | Searches | Database queries | Cache hits | Average | p95 |
|---|---|---|---|---|---|
| No cache | 1,000 | 2,000 | 0 | 2.7 ms | 3.2 ms |
| Cache-aside, TTL 30 s | 1,000 | 2 | 999 | 2.3 ms | 4.0 ms |

A second run without a cache gave 4.2 ms average and 9.8 ms p95 with the same 2,000 queries:
the times move from run to run, the query count does not. (My first measurement, before Docker
was installed, used a local PostgreSQL 18.4: 4.8 ms average, 9.2 ms p95, also 2,000 queries.)

A second cached run (after another FLUSHALL) gave 2.0 ms average and 4.3 ms p95, again with
2 queries, 999 hits and 1 miss.

- **S1 (p95 ≤ 1 second):** both runs meet it easily here — a few milliseconds — with two rooms and one user.
- **What the cache removed:** 1,998 of 2,000 database queries (99.9%). With the 40 rooms of
  `capacity.md` it would remove 39,960 of 40,000.
- **Why the times hardly changed on my laptop:** with only 2 rooms, a search is two tiny indexed
  queries to a PostgreSQL on the same machine, which costs about as much as one round trip to Redis
  through Docker's port forwarding. The time a single search takes is not where the cache helps
  here; it helps the **database** — 1,998 fewer questions to the one shared PostgreSQL, which is what
  limits the app at the peak (133 queries/s with 40 rooms) and what S6 (energy per search) counts.
  The counts are exact; the times are noisy and depend on the laptop.

## Stale result

From an empty database and an empty cache (`docker compose down -v`, `docker compose up -d`),
four requests within 30 seconds, then one more after the TTL:

| # | Request | Answer | What happened |
|---|---|---|---|
| 1 | Search 12–14 Nov | 200, R7 and R8 | Miss: the copy "R7,R8" is kept for 30 s |
| 2 | Maya books R7 for 12–14 Nov | 201 R101 | Saved in PostgreSQL; the copy is not touched |
| 3 | Search 12–14 Nov again | 200, **R7 and R8** | Hit: **stale** — R7 is booked, the copy says it is free |
| 4 | Omar asks for R7 for 13–15 Nov | 409 Unavailable | BookingService asks PostgreSQL, not the cache: **the rule holds** |
| 5 | Search again 31 s later | 200, R8 only | The copy expired (TTL), so the search asked PostgreSQL |

`GET /stats` afterwards: 3 searches, 1 hit, 2 misses.

A stale copy can **mislead a search** (a guest sees R7 as free for up to 30 s and gets 409 when
booking), but it can **never decide a booking**: POST /reservations never reads the cache.

## After invalidation (Step 6)

A successful booking (201) or cancel (204) now runs `INCR availability:version` **after** the unit
of work has saved it in PostgreSQL. Every search builds its key with the version, so after a change
it builds a new key, misses, and asks PostgreSQL. A 409 or 400 changes nothing and does not raise it.

The same four requests from an empty database and cache:

| # | Request | Answer |
|---|---|---|
| 1 | Search 12–14 Nov | 200, R7 and R8 (miss, key `availability:v0:…`) |
| 2 | Maya books R7 | 201 R101 → version becomes 1 |
| 3 | Search again | 200, **R8 only** — fresh (miss on `availability:v1:…`) |
| 4 | Omar books R7 | 409 Unavailable |

`redis-cli KEYS *` afterwards: `availability:v0:2026-11-12:2026-11-14` (the old copy — nobody asks
for it any more, Redis deletes it when its 30 s are over), `availability:v1:2026-11-12:2026-11-14`
and `availability:version` = 1.

Why a version instead of deleting keys: a booking for 12–14 Nov changes every cached stay that
overlaps those nights (11–13, 13–20, …). Finding and deleting all of them is hard; raising one
number makes them all unreachable at once. The TTL is the second safety net: if an invalidation is
ever missed, a wrong copy lives at most 30 s.

Tests: two new API tests — the second search is a cache hit (`/stats` = 2 searches, 2 queries,
1 hit, 1 miss), and a booking and a cancel each make the next search fresh. With the invalidate
line removed from POST, the second test failed; put back, all green: 14 tests + 3 contracts.

## Hot key and the next bottleneck (Step 7)

`python tools/measure.py 2026-12-31 2027-01-02` → 1,000 searches, 2 database queries, 999 hits,
1 miss (1.8 ms average, 4.3 ms p95).

- **Hot key:** at New Year everyone searches 31 Dec–2 Jan, so one key,
  `availability:v{version}:2026-12-31:2027-01-02`, answers almost every search. Even with Redis on
  several servers, one key lives on one of them, so that server does most of the work.
- **Every booking throws the copy away:** Nora booked R8 for New Year (201 R102, request body
  `docs/requests/nora-r8-new-year.json`); the version went from 1 to 2, the next search missed and
  stored `availability:v2:2026-12-31:2027-01-02` (only R7 free) next to the old `…v1…` copy.
  `KEYS` 32 s later: only `availability:version` left — the TTL cleaned up the old copies.
  In a busy sale every booking empties the cache, so the hit rate falls.
- **The bottleneck moved:** searches now cost Redis, not PostgreSQL. What is left for PostgreSQL is
  mostly `POST /reservations` — 3 questions per booking (has_overlap, count, save), and they must be
  exact. Two bookings for R7 at the same moment can still both pass the check (the P03 race):
  that is the next bottleneck, and P09 fixes it in PostgreSQL.
- Possible fixes for the hot key, later: a very short copy inside each app instance, or several
  copies of the key.
