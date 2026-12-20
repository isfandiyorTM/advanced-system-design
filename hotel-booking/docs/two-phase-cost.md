# What two-phase commit costs

Measured with `python tools/commit_cost.py`: the same small job (one row in each database) 200 times
each way, after 20 to warm up. Both databases in Docker Desktop on my laptop.

| Run | One after the other (median) | Two-phase commit (median) | Two-phase adds |
|---|---|---|---|
| 1 | 9.1 ms | 18.3 ms | 9.2 ms |
| 2 | 8.6 ms | 17.5 ms | 9.0 ms |
| 3 | 9.5 ms | 18.7 ms | 9.2 ms |

**Why about twice as long:** one after the other writes to disk two times (two commits). Two-phase
commit writes five times: two `PREPARE TRANSACTION`, the decision row, two `COMMIT PREPARED`.

**What the number does not show:** during those 18 ms the room and the guest's money stay locked, not
only for a moment at the end. If the two databases were in different cities, each of the five writes
would also wait for the network, and the locks would be held for all of it.
