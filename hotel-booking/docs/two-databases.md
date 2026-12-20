# Two databases, one booking

Everything here was typed by hand in psql: one terminal on the hotel database, one on the payments
database. Omar books R8 for the night of 24 December: one night, 120 EUR.

## One after the other (Step 2, part A)

| Moment | Hotel database | Payments database |
|---|---|---|
| Both pieces of work done | R901 written, not committed | 120 taken from Omar, payment written, not committed |
| The hotel database commits | R901 is visible to everybody | still not committed |
| The app "dies" (I close psql without COMMIT) | R901 Confirmed | rolled back: no payment row, Omar still has 500.00 |

Result: a room booked and nobody paid. No error appeared, and no table says that the two belonged
together, so nothing will ever finish the other half. I repaired it by hand with
`DELETE FROM reservations WHERE id = 'R901'` - which works only if a person notices.

## Promises first (Step 2, part B)

The same job as R902, with `PREPARE TRANSACTION` in place of the first `COMMIT`.

| Moment | Hotel database | Payments database |
|---|---|---|
| Both prepared | `booking-R902`: nobody can see the booking yet | `payment-R902`: Omar still shows 500.00 |
| Both psql sessions closed | still prepared | still prepared |
| I write the decision | `decisions`: R902 commit | - |
| `COMMIT PREPARED` on both | R902 Confirmed | 120.00 taken, Omar has 380.00 |

The gap between the two commits is still there. The difference is that both sides promised before the
gap, so a crash inside it loses nothing: whoever comes back reads the decision and finishes both.

## The coordinator killed between the phases (Step 5)

The app started with `HOTEL_CRASH_BETWEEN_PHASES=1` stops itself right after the decision is written and
before either database is told. Maya books R7, 12-14 November: curl gets no answer, the app is gone.

What it left behind:

| | Hotel database | Payments database |
|---|---|---|
| `pg_prepared_xacts` | `booking-R105` | `payment-R105` |
| What others see | no R105 | Maya still shows 260.00 |
| The decision | R105: commit | - |

**Who waited.** I started the app again normally and Omar asked for R7, 13-15 November. He got no answer
and no error. `pg_stat_activity` showed him waiting for a lock, blocked by `{0}`: process 0 means no
session at all. `pg_locks WHERE pid IS NULL` showed six locks in the hotel database and four in payments.
The promise itself holds them, so restarting the app does not free them, and nothing times out.

**How I finished it.** The decisions table said R105 commit, so `COMMIT PREPARED 'booking-R105'` in one
database and `COMMIT PREPARED 'payment-R105'` in the other. Omar's request, after 8 seconds of waiting,
answered 409 at once. R7 is Maya's, she has 20.00, and nothing is left prepared.

| The decisions table says | What to do on both databases | Why |
|---|---|---|
| commit | `COMMIT PREPARED` | it was decided before the crash; one side may already have finished |
| no row | `ROLLBACK PREPARED` | the decision is always written first, so nobody was told to commit |
| abort | `ROLLBACK PREPARED` | it was decided to undo |
