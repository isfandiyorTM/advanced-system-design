# How far behind the replica runs

Measured on my laptop, 10 December 2026, in psql on the primary, with
`SELECT replay_lag, pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn) AS bytes_behind FROM pg_stat_replication;`
The burst is `INSERT INTO lag_test SELECT g, repeat('x', 100) FROM generate_series(1, 200000) g;`
(200,000 rows in one statement).

| Moment | replay_lag | bytes_behind |
|---|---|---|
| Quiet, nothing being written | 00:00:00.001 | 0 |
| Burst 1, straight after | 00:00:00.046 | 16,695,944 |
| Burst 1, one second later | 00:00:00.047 | 0 |
| Burst 2, straight after | 00:00:00.093 | 14,430,984 |
| Burst 2, one second later | 00:00:00.005 | 0 |
| Burst 3, straight after | 00:00:00.025 | 12,995,424 |
| Burst 3, one second later | 00:00:00.011 | 0 |

**Which number to trust right after a large write:** `bytes_behind`. Straight after each burst it
said 13–17 MB of changes were not applied on the replica yet, while `replay_lag` still showed a few
milliseconds — `replay_lag` describes how late the last change the replica *finished* was, so it
looks small exactly while the replica is busy catching up. Within one second the replica had caught
up every time (0 bytes behind). So on my laptop the replica is usually milliseconds behind and, after
a big burst, up to about a second — never zero by guarantee.

## When a machine stops (Step 5)

### Experiment 1 — asynchronous (how the hotel runs): stop the replica

```text
=== Experiment 1: asynchronous (the default) - stop the replica
 Container hotel-booking-replica-1 Stopped 
> read R101 (no cookie)
HTTP/1.1 200 OK
hotel-read-from: primary
{"id":"R101","room":"R7","checkIn":"2026-11-12","checkOut":"2026-11-14","status":"Confirmed"}
> book Nora R7
201 in 0.009640 s
 Container hotel-booking-replica-1 Started 
```

**Stopping the replica cost nothing visible:** reads fell back to the primary (the app logged
"The replica did not answer …; reading from the primary.") and bookings went on at full speed.

### Experiment 2 — synchronous: the primary waits until the replica has applied each commit

```text
=== Experiment 2: synchronous - the primary waits for the replica
   state   | sync_state 
-----------+------------
 streaming | sync
(1 row)

> book Nora R8, then read it straight away with no cookie
201 in 0.011926 s
HTTP/1.1 200 OK
hotel-read-from: replica
 Container hotel-booking-replica-1 Stopped 
> book Ali R7 with the replica stopped (curl gives up after 10 s)
-- on the primary, while curl waits:
 wait_event | state  | query  
------------+--------+--------
 SyncRep    | active | COMMIT
(1 row)

 ali_bookings 
--------------
            0
(1 row)

000 in 10.011121 s
 Container hotel-booking-replica-1 Started 
-- after starting the replica:
 ali_bookings 
--------------
            1
(1 row)

=== put it back
 sync_state 
------------
 async
(1 row)

```

**Synchronous helped and hurt:** while both run, the replica already has every committed booking
(Nora's R103 read from the replica straight away, no cookie needed). But with the replica stopped,
**the primary stopped accepting bookings**: Ali's COMMIT waited in `SyncRep`, he got no answer at
all (curl gave up after 10 s), and his booking only appeared when the replica came back. With
synchronous replication, losing the replica means losing writes. The primary is back to `async`.
