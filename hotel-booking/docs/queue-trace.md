# The confirmation email, taken out of the request

## What the email was costing the guest

App started with `HOTEL_EMAIL_SECONDS=1` (the simulated mail server takes one second, like a real
slow one), fresh database. One booking with curl.exe: `201 in 1.02 s`. Then `python tools/burst.py`:

```text
Sending 30 bookings, one after another...

Accepted: 30
Rejected: 0
Slowest booking: 1.05 s
Total: 30.9 s

GET /stats
{"searches":0,"databaseQueries":93,"cacheHits":0,"cacheMisses":0}
```

Thirty seconds for about thirty milliseconds of work: every guest waited a full second for a room
that was already theirs. The booking itself (check, insert, commit) takes a few milliseconds; the
rest is `send_confirmation`, called from inside `reserve()` while the request waits. If the mail
server were down instead of slow, the guest would wait for its timeout.

## With a queue in front of the sender

`QueuedNotificationSender` keeps the same `NotificationSender` promise, so BookingService did not
change: `reserve()` hands over a Confirmation and carries on; a background worker thread sends it.
Same 1-second sender, three bookings with curl.exe:

```text
booking 1: 201 in 0.012934 s
booking 2: 201 in 0.008167 s
booking 3: 201 in 0.007982 s
```

From about 1 s to about 10 ms. The guest no longer waits for the email.

## Why an unbounded queue is not the answer

`HOTEL_EMAIL_SECONDS=1`, `HOTEL_QUEUE_CAPACITY=10000` (effectively unbounded), `python tools/burst.py`:

```text
Sending 30 bookings, one after another...

Accepted: 30
Rejected: 0
Slowest booking: 34 ms
Total: 0.2 s

GET /stats
{"searches":0,"databaseQueries":90,"cacheHits":0,"cacheMisses":0,"notificationsAccepted":30,"notificationsRejected":0,"notificationsCompleted":0,"notificationsQueued":29}
```

accepted 30, rejected 0, **queued 29**. Every guest was answered at once — and 29 emails are
sitting in memory, waiting for a worker that sends one per second. Nothing refused them, and
nothing would have refused thirty thousand: with a burst of 30,000 the queue would hold ~30,000
emails, the last guest would get theirs about 8 hours later, memory would keep growing, and if the
process died every one of them would be lost. A queue that answers every request instantly looks
like success; the `notificationsQueued` counter is the only thing that says it is not.

## With a bound, and counted rejections (backpressure)

Default capacity 10, `HOTEL_EMAIL_SECONDS=1`, `python tools/burst.py`:

```text
Sending 30 bookings, one after another...

Accepted: 30
Rejected: 0
Slowest booking: 36 ms
Total: 0.3 s

GET /stats
{"searches":0,"databaseQueries":90,"cacheHits":0,"cacheMisses":0,"notificationsAccepted":11,"notificationsRejected":19,"notificationsCompleted":0,"notificationsQueued":10}
```

12 seconds later, `GET /stats`:

```text
{"searches":0,"databaseQueries":90,"cacheHits":0,"cacheMisses":0,"notificationsAccepted":11,"notificationsRejected":19,"notificationsCompleted":11,"notificationsQueued":0}
```

- Every booking was accepted: all 30 guests have their rooms.
- accepted 11 + rejected 19 = 30; queued never above 10. 19 confirmation emails were **refused on
  purpose** because the queue was full — and counted, not lost silently.
- 12 s later: completed 11 = accepted 11, queued 0. Nothing the queue accepted went missing.
- The booking and the email now succeed and fail separately. That is backpressure: the slow
  consumer (the mail server) pushes back on the fast producer (bookings) instead of work piling up.

**What does `rejected > 0` in normal running tell you?** That the queue is too small or the sender
too slow for the real load: either raise the capacity / add workers, or fix the sender. Climbing
`queued` with nothing unusual happening means the same.

Tests (`NotificationQueueTests`): a booking does not wait for a slow confirmation; a burst bigger
than the bound is refused and counted (asserting the invariants, not an exact split); a drained
shutdown finishes everything it accepted. 19 tests + 3 contracts green.

## What stopping the app does

**Polite stop (Ctrl+C / Ctrl+Break) right after a burst** — the app's lifespan shutdown hook calls
`close(drain=True)`: the worker finishes every queued email before the process ends.

```text
{"searches":0,"databaseQueries":90,"cacheHits":0,"cacheMisses":0,"notificationsAccepted":11,"notificationsRejected":19,"notificationsCompleted":0,"notificationsQueued":10}
--- stopped (polite) in 11.0 s; the app printed at the end:
INFO:     Shutting down
Draining the notification queue...
Notification worker stopped. NotificationCounts(accepted=11, rejected=19, completed=11, queued=0)
```

The stop took 11 s (10 queued emails at 1 s each, plus the one in flight) and ended with
accepted 11 = completed 11, queued 0.

My first version put the drain in a `finally:` after `uvicorn.run(...)`, as the course does. Tested,
it **never ran**: uvicorn 0.54 re-raises the stop signal after its own shutdown, and on Windows the
process ended right there, with 10 emails still queued. FastAPI's lifespan shutdown runs *inside*
uvicorn's graceful shutdown, so that is where the drain lives now.

**Killed process (`Stop-Process -Force`, like `kill -9` or a power cut) right after a burst:**

```text
{"searches":0,"databaseQueries":90,"cacheHits":0,"cacheMisses":0,"notificationsAccepted":11,"notificationsRejected":19,"notificationsCompleted":0,"notificationsQueued":10}
--- stopped (kill) in 0.0 s; the app printed at the end:
(nothing - the process was killed)
```

Nothing ran. The 10 queued confirmations were only in the process's memory, so they are gone —
and because the counters were in memory too, nothing even records that they existed.

## What this design still loses

- **A killed or crashed process loses every queued email.** The queue lives in memory; the
  reservations are safe in PostgreSQL, but the promise to email those guests is not written
  anywhere. A drain only helps a polite shutdown.
- **Refused emails (the bound) are counted but never sent.** The guest has the room but no
  confirmation unless someone resends.
- **A send that throws is lost** (counted as accepted, never completed).
- **The fix is a transactional outbox:** write "send a confirmation for R101" as a row in
  PostgreSQL *in the same transaction* as the reservation, and let a worker read and send from that
  table. Then a crash loses nothing: the job is on disk until it is done (P12c / P17).
