# Cache experiment: the free-room search

PostgreSQL is the source of truth. Redis keeps copies of search answers for 30 seconds.

## Measurements

1,000 searches for 12–14 Nov, one after another, with the measurement tool (`python tools/measure.py`).
Times from my laptop (Windows 11, PostgreSQL 18.4 on the same machine); yours will differ.

| Run | Searches | Database queries | Cache hits | Average | p95 |
|---|---|---|---|---|---|
| No cache | 1,000 | 2,000 | 0 | 4.8 ms | 9.2 ms |

A second run without a cache gave 6.1 ms average and 8.7 ms p95 with the same 2,000 queries:
the times move a little from run to run, the query count does not.
