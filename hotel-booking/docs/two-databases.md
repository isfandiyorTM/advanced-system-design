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
