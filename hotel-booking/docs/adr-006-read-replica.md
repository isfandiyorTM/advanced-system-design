# ADR-006: Reads that may be a moment old go to a replica

## Status
Accepted, 10 December 2026 (P12). Builds on ADR-002 (cache), ADR-003 (the booking rule) and ADR-005.

## Context
Every read so far hit the one primary that also takes every write. A streaming replica can take the
reads that may be a moment old. Measured on my laptop (`docs/replica-lag.md`): the replica is
normally about 1 ms behind; straight after a burst of 200,000 rows it was 13–17 MB behind
(`bytes_behind`) while `replay_lag` still showed a few ms; one second later it had caught up.
"Usually milliseconds" is not "never": with the replay paused, Maya booked R101 (201) and her very
next refresh said **404 — there is no reservation R101**.

## Decision
Which server answers each request:

| Request | Answered by |
|---|---|
| `POST /reservations`, `DELETE /reservations/{id}` | the **primary** — every write, in one transaction |
| The checks inside a write (P09's overlap pre-check, P11's idempotency key) | the **primary** |
| `GET /reservations/{id}` (the booking page) | the **replica**, unless the client wrote in the last 5 s |
| `GET /rooms/availability` on a cache miss | the **replica**, unless the client wrote in the last 5 s |
| Any read when the replica cannot be reached | the **primary** (fallback) |

**Read your own writes:** a successful booking or cancel sets the `hotel-wrote-at` cookie for 5 s
(`HOTEL_READ_YOUR_WRITES_SECONDS`); while a request carries it, its reads go to the primary. The
window is far longer than any lag measured. Replication stays **asynchronous**. Every read answer
carries `Hotel-Read-From` (diagnostic).

## Consequences
- The primary does less read work; reads scale by adding replicas.
- A guest always sees her own change; **other** people may see a booking a moment late (a reader
  without the cookie got 404 for R101 while the replica was paused). That is accepted for reads.
- The window lives in a cookie, so it works across app instances, but a guest who books on her phone
  and refreshes on her laptop is "someone else" for 5 s.
- **The cache can hold a replica's stale answer for 30 s:** a search that misses the cache reads
  the replica; if the replica is behind, that older answer is cached for up to 30 s (ADR-002).
  Invalidation after every write helps, but a miss that reads a lagging replica can still re-cache
  stale data. A booking itself never trusts the cache or the replica.
- **If the primary is lost**, the asynchronous replica may not have the last committed bookings —
  promoting it would lose them. Failover is not set up here.
- If the replica stops, reads fall back to the primary (tested); the slot keeps up to 1 GB of
  changes so it can catch up.

## Rejected
- **Synchronous replication** (`synchronous_commit = remote_apply`): the replica would always have
  every committed booking, so no cookie would be needed — but Step 5 showed what it costs: with the
  replica stopped, **the primary stopped accepting bookings** (Ali's COMMIT hung in `SyncRep`, no
  answer in 10 s). One more machine became able to stop all bookings.
- **Send every read to the replica:** the guest who just booked would sometimes not see her own booking.
- **Send every read to the primary:** correct, but then the replica takes no load at all.
- **Remember recent writers inside the app process** instead of a cookie: breaks with more than one
  app instance — the next request may go to another one.
