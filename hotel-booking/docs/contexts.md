# Hotel contexts

## Words

| Word | Meaning here | Name in our code |
|---|---|---|
| Stay | Check-in to check-out, half-open: 12–14 Nov = the nights of the 12th and 13th | `DateRange` (`check_in`, `check_out`) |
| Reservation | Guest + room + stay + status, with an id such as R101 | `Reservation` |
| Confirmed | The room is promised to this guest for these nights | `ReservationStatus.CONFIRMED` |
| Guest | The person who stays; known by name and email (Maya, maya@example.com) | `Guest` |
| Room | One room the hotel sells, known by its number: R7, R8 | `Room` (`number`, `type`) |
| Room type | The kind of room: Standard (R7) or Deluxe (R8) | `Room.type` |
| Nightly price | What one night in the room costs; Deluxe costs more than Standard | not in code yet |
| Out of service | The room is not on sale for a while, e.g. R8 closed next week for repairs | not in code yet |
| Cancelled | The promise is withdrawn; the nights are free again, the reservation is kept as history | `ReservationStatus.CANCELLED` |
| Book | Ask for a room for a stay and get Accepted + an id, or a reason why not | `BookingService.reserve(guest, room, stay)` |
| Cancel | Withdraw a reservation, e.g. Maya cancels R101 | `BookingService.cancel(reservation_id)`, `Reservation.cancel()` |
| Free rooms | Rooms with no Confirmed reservation sharing a night with the stay | `BookingService.find_free_rooms(stay)` |
| Deposit | 30% of the stay's price, taken when the guest books | not in code yet |
| Paid | The deposit was taken successfully | not in code yet |
| Declined | The card or payment was refused; no money taken | not in code yet |
| Confirmation message | The email or SMS telling the guest the booking is confirmed | `NotificationSender.send_confirmation(reservation)` |
| Sent | The message reached the email/SMS provider | not in code yet |
| Failed | The message could not be sent; the booking stays (rule R6) | only as `BookingResult.notification_failed` |

## Rooms

Job: knows which rooms the hotel sells.

| Word | Meaning here |
|---|---|
| Room | One room the hotel sells: R7, R8 |
| Room type | Standard or Deluxe |
| Nightly price | What one night costs; depends on the room type |
| Out of service | The room is not on sale for a while |

Rules this context owns:
- A room that is out of service is not offered to guests. (card 4)
- The nightly price depends on the room type. (card 5)

## Reservations

Job: decides whether a guest gets a room for some nights, and keeps every reservation.

| Word | Meaning here |
|---|---|
| Stay | Check-in to check-out, half-open: 12–14 Nov = the nights of the 12th and 13th |
| Reservation | Guest + room number + stay + status, with an id such as R101 |
| Confirmed | The room is promised to this guest for these nights |
| Cancelled | The promise is withdrawn; the nights are free again |
| Guest | The person who stays, with name and email |
| Book | Ask for a room for a stay; get Accepted + id, Unavailable or InvalidDates |
| Cancel | Withdraw a reservation; it stays as history |
| Free rooms | Rooms with no Confirmed reservation sharing a night with the stay |

Rules this context owns:
- A room never has two Confirmed reservations that share a night. (card 1)
- Check-out must be after check-in. (card 2)
- Cancelling a reservation frees its nights for new bookings. (card 3)

## Payments

Job: takes deposits and records whether they were paid.

| Word | Meaning here |
|---|---|
| Deposit | 30% of the stay's price, taken when the guest books |
| Paid | The deposit was taken |
| Declined | The payment was refused; no money taken |

Rules this context owns:
- The deposit is 30% of the stay's price. (card 6)
- Only a Paid deposit can be refunded. (card 7)

## Notifications

Job: tells guests what happened, by email or SMS.

| Word | Meaning here |
|---|---|
| Confirmation message | The email or SMS that tells the guest the booking is confirmed |
| Sent | The message was handed to the email/SMS provider |
| Failed | The message could not be sent |

Rules this context owns:
- A failed message is recorded as Failed and never changes the reservation. (card 8)

## Same word, different meaning

| Word | Rooms | Reservations | Payments | Notifications |
|---|---|---|---|---|
| Room | R8 itself: Deluxe, its nightly price, in or out of service | Only the number R8 written on a reservation | Not used | Just text in the message: "Room R8" |
| Status | In service / out of service | Confirmed / Cancelled | Paid / Declined | Sent / Failed |
| Cancel | Take a room off sale | Withdraw a reservation (it stays as Cancelled history) | Refund a deposit | Not used |

If Notifications could change a reservation's status to Failed, a failed SMS would overwrite
Maya's Confirmed R101 and she would lose room R7 just because a message did not go out — breaking
rule R6 (a failed message must never lose a booking). So each context keeps its own status.

## Rule owners

The owner of a rule is the context that keeps all the data the rule has to read.

| Card | Rule | Owner | Why this owner |
|---|---|---|---|
| 1 | A room never has two Confirmed reservations that share a night. | Reservations | It keeps every reservation of the room, so it can check them all together. (In code: `Reservation.blocks()` + `has_overlap()`.) |
| 2 | Check-out must be after check-in. | Reservations | The stay is its word, and it refuses wrong dates before anything else (`DateRange.is_valid()`). |
| 3 | Cancelling a reservation frees its nights for new bookings. | Reservations | Only it knows the status; Cancelled reservations stop blocking. |
| 4 | A room that is out of service is not offered to guests. | Rooms | It knows which rooms are on sale. |
| 5 | The nightly price depends on the room type (Deluxe costs more than Standard). | Rooms | It keeps each room's type and price. |
| 6 | The deposit is 30% of the stay's price. | Payments | Money rules belong to Payments; it asks Rooms for the nightly price. |
| 7 | Only a Paid deposit can be refunded. | Payments | It keeps the payment status (Paid / Declined). |
| 8 | A failed message is recorded as Failed and never changes the reservation. | Notifications | It keeps the message status; it never touches Reservations' data (rule R6). |
