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
