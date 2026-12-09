# Hotel booking app

The course project. It starts in P03 as one Python file that keeps everything in memory, and
each practice after that improves it.

## Run it

Needs Python 3.10 or newer. The app itself needs no packages; the architecture check
(since P06) needs import-linter, installed once in a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\activate                 # macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

```powershell
python main.py                   # the normal demo (9 lines)
python main.py --race            # two guests book the same room at the same moment
python -m unittest -v            # the 8 tests
lint-imports                     # the 3 module-border checks
```

## Files

```
hotel-booking/
├── docs/
│   ├── requirements.md     R1–R6, examples and proof lines
│   ├── design-notes.md     short answers from each step
│   ├── quality-scenarios.md stakeholders and S1–S6 (P05)
│   ├── contexts.md         the four bounded contexts, rule owners, borders (P05)
│   └── diagrams.drawio     7 pages: Use cases, Classes,
│                           Sequence - book, Sequence - cancel, Activity - book,
│                           Classes - after (P04), Context map (P05)
├── hotel_booking/          the app, one job per file (since P04)
│   ├── domain.py           DateRange, Guest, Room, Reservation, ReservationStatus
│   ├── booking.py          BookingService, BookingResult
│   ├── stores.py           ReservationStore (protocol), InMemoryReservationStore
│   └── notifications.py    NotificationSender (protocol), email and SMS senders
├── main.py                 the demo and the race; picks the real store and sender
└── test_booking_service.py the tests
```

Open `docs/diagrams.drawio` at <https://app.diagrams.net> (File → Open from → Device), or with
the draw.io extension in VS Code.
