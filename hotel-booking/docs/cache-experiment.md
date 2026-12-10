# Cache experiment: the free-room search

PostgreSQL is the source of truth. Redis keeps copies of search answers for 30 seconds.

## Measurements

1,000 searches for 12–14 Nov, one after another, with the measurement tool (`python tools/measure.py`).
Times from my laptop (Windows 11, PostgreSQL 18 and Redis in Docker Desktop); yours will differ.

| Run | Searches | Database queries | Cache hits | Average | p95 |
|---|---|---|---|---|---|
| No cache | 1,000 | 2,000 | 0 | 2.7 ms | 3.2 ms |

A second run without a cache gave 4.2 ms average and 9.8 ms p95 with the same 2,000 queries:
the times move from run to run, the query count does not. (My first measurement, before Docker
was installed, used a local PostgreSQL 18.4: 4.8 ms average, 9.2 ms p95, also 2,000 queries.)
