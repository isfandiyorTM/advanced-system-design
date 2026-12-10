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
