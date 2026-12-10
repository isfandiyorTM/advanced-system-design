# ADR-004: Send confirmation emails from a bounded queue

- Status: accepted
- Date: 2026-12-10
- Extends ADR-003 (the booking rule in the database).

## Context

Sending the confirmation email inside the booking request made a few-millisecond booking take a
full second with a 1-second mail server: one booking 1.02 s, 30 bookings 30.9 s
(`docs/queue-trace.md`). The guest waited for a mail server for no reason — the room is theirs the
moment the reservation is committed.

The obvious first fix, an unbounded queue, trades a slow request for unbounded memory: a burst of
30 bookings left 29 emails queued in memory; a burst of 30,000 would leave 30,000, and a crash
would lose all of them.

## Decision

Send confirmations from a **bounded in-memory queue** drained by a background worker
(`QueuedNotificationSender`).

- The queue holds **10** jobs (`HOTEL_QUEUE_CAPACITY`) and there is **1** worker (`HOTEL_WORKERS`).
- When the queue is full a job is **refused and counted**, never waited for. The booking still
  succeeds: a confirmation is not a booking.
- Four counters on `GET /stats`: accepted, rejected, completed, queued — with the invariant
  `accepted = completed + queued` once nothing is in flight.
- Stopping the app politely drains the queue first (FastAPI lifespan shutdown).

## Alternatives considered

- **No queue (send inside the request):** rejected by the measurement — every guest waits a second,
  and a mail-server outage becomes a booking outage.
- **An unbounded queue:** no answer to "the consumer is slower than the producer for long enough";
  the limit becomes the machine's memory, chosen by accident (29 queued after 30 bookings).
- **An actor per room:** would serialise a room's bookings in memory, moving the booking rule out of
  the database (against ADR-003); much bigger than an email needs.
- **A reactive pipeline:** backpressure built in, but we have one stage.
- **Fork–join / parallel streams:** wrong shape — nobody waits for the email.
- **Structured concurrency:** a task cannot outlive its scope — but the email must outlive the request.
- **Software transactional memory:** solves composing shared in-memory state; there is none here.

## Consequences

- A booking answers in about 10 ms and no longer depends on the mail server being up.
- Under a burst some guests get a room and no email — measured: 30 bookings → 11 emails accepted,
  19 refused. Now a counted, visible number (`notificationsRejected`) instead of a silent delay.
- The counters are the monitoring: `rejected` above zero in normal running means the bound, the
  worker count or the sender is wrong.
- The queue is in memory. A polite shutdown drains it (tested: waited 11 s, completed 11 of 11);
  a killed process loses it, and nothing records what was lost.
- The booking and the confirmation now succeed and fail independently.

## When to revisit

- When a lost confirmation stops being acceptable → a transactional outbox in PostgreSQL (P12c/P17).
- When `notificationsRejected` is regularly above zero.
- When there are several app instances: each has its own in-memory queue and counters.
