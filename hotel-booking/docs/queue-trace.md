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
