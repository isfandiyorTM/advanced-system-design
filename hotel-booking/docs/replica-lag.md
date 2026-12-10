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
