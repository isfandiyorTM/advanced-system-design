# ADR-007: a booking and its deposit commit together, with two-phase commit

## Status

Accepted (P12b).

## Context

A booking now takes a deposit of 120 EUR a night. The money is in a second PostgreSQL, the payments
database, which commits on its own. If the two commit one after the other, there is a moment when half of
the job is done. I made that happen by hand: booking R901 had no payment, and nothing anywhere recorded
that the two belonged together (`docs/two-databases.md`).

## Decision

The app is the coordinator. For a booking that took a deposit, in this order:

1. `PREPARE TRANSACTION 'booking-R<n>'` on the hotel database, then `'payment-R<n>'` on payments.
2. Write the decision in the `decisions` table, in its own transaction.
3. `COMMIT PREPARED` on both.

- A no from either side means abort: whatever was asked is rolled back and the guest gets 402 or 503.
- After the decision is written nothing is undone. A `COMMIT PREPARED` that fails is finished later.
- A cancel, or a retry answered from its Idempotency-Key, changes one database and commits there alone.
- `max_prepared_transactions` is 10 on the hotel database, the replica and payments.
- The deposit is not given back when a guest cancels. That is the hotel's rule.

## Consequences

- No booking without its payment and no payment without its booking, even through a crash (Step 5).
- Five writes to disk instead of two: 18 ms instead of 9 ms at the median (`docs/two-phase-cost.md`).
- The room and the guest's money are locked for the whole exchange, not only at the end.
- **The blocking window:** if the app dies between the phases, the rows stay locked with no error and no
  timeout until somebody finishes them. There is no automatic recovery here, so a person has to watch
  `pg_prepared_xacts` on both databases.
- The confirmation email is queued before the commit, so a booking aborted at its last step could still
  send one. P12c's outbox repairs that.
- It only works because both databases are ours. A card company will not run `PREPARE TRANSACTION` for us.

## Rejected

- **One after the other:** the half-made booking of Step 2.
- **One database for both:** the cheapest correct answer, and the right one if the hotel kept the money in
  its own database. Here payments stands for a separate system.
- **A saga** (commit every step, make amends if a later one fails): no locks across two systems, but others
  can see the half-finished state, and an undo can fail too. P12c builds it.
