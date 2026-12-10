# Hotel booking app

The course project. It starts in P03 as one Python file that keeps everything in memory, and
each practice after that improves it.

## Run it

Needs Python 3.10+ and, for the web app, PostgreSQL (Docker Desktop).

```powershell
python -m venv .venv
.venv\Scripts\activate                 # macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
```

```powershell
docker compose up -d             # PostgreSQL 18 primary + streaming replica (port 5433) + Redis 8
python main.py                   # the API on http://localhost:5080 (see docs/openapi.yaml)
python main.py --demo            # the console demo (9 lines)
python main.py --race            # two guests book the same room at the same moment (list store)
python -m unittest -v            # 27 tests (8 booking + 3 queue + 16 API), no database or Redis needed
lint-imports                     # the 3 module-border checks
python tools/capacity.py         # the capacity estimate
python tools/measure.py          # 1,000 searches: times + GET /stats difference (app running)
python tools/race_http.py        # two bookings at once (start the app with HOTEL_SLOW_STEP=1)
python tools/guard_experiment.py lock|optimistic   # P09 guard-row experiments
python tools/burst.py            # 30 bookings at once, then GET /stats (try HOTEL_EMAIL_SECONDS=1)
```

Settings (environment variables): `HOTEL_PORT` (5080), `HOTEL_SLOW_STEP` (pause between check and
save, P09), `HOTEL_EMAIL_SECONDS` (slow mail server), `HOTEL_QUEUE_CAPACITY` (10), `HOTEL_WORKERS` (1)
(P10), `HOTEL_READ_YOUR_WRITES_SECONDS` (5), `HOTEL_REPLICA_PORT` (5433) (P12), `HOTEL_DB_PORT`, `HOTEL_REDIS_PORT`.

`GET /reservations/{id}` reads the replica (header `Hotel-Read-From` says which database answered),
except for 5 s after the same client booked or cancelled (cookie `hotel-wrote-at`) (P12).
Send `Idempotency-Key: <any unique value>` with POST /reservations to make a retry safe (P11).
Try the API with the request bodies in `docs/requests/` — see `docs/api-check.md`.

## Files

```
hotel-booking/
├── docs/
│   ├── requirements.md     R1–R6, examples and proof lines
│   ├── design-notes.md     short answers from each step
│   ├── quality-scenarios.md stakeholders and S1–S6 (P05)
│   ├── contexts.md         the four bounded contexts, rule owners, borders (P05)
│   ├── adr-001-modular-monolith.md   why one app with four modules (P06)
│   ├── capacity.md, openapi.yaml, api-check.md, requests/   (P07)
│   ├── cache-experiment.md, adr-002-cache-availability.md   (P08)
│   ├── interleaving.md, adr-003-booking-concurrency.md      (P09)
│   ├── queue-trace.md, adr-004-notification-concurrency.md  (P10)
│   ├── adr-005-idempotent-booking.md                        (P11)
│   ├── replica-lag.md, adr-006-read-replica.md              (P12)
│   └── diagrams.drawio     8 pages: Use cases, Classes,
│                           Sequence - book, Sequence - cancel, Activity - book,
│                           Classes - after (P04), Context map (P05), Modules (P06)
├── db/pg_hba.conf          lets the replica connect (P12)
├── db/init.sql             the two tables, R7 and R8 (P07); id sequence + no-overlap constraint (P09); idempotency_keys (P11); replication slot (P12)
├── hotel_booking/          the app: four modules (since P06) + api.py (P07), api_cache.py (P08), api_retry.py (P11), api_reads.py (P12)
│   ├── rooms/              Room, RoomCatalog | internal: InMemoryRoomCatalog
│   ├── reservations/       BookingService, the booking rule | internal: InMemoryReservationStore
│   ├── payments/           PaymentService, PaymentStatus | internal: SimulatedPaymentService
│   └── notifications/      Confirmation, NotificationSender | internal: email and SMS senders
├── main.py                 wiring + demo + race: the only app file that names internal code
├── pyproject.toml          the 3 module-border checks (import-linter)
├── docker-compose.yml      PostgreSQL 18 (P07)
├── requirements.txt        pinned packages
├── test_api.py             4 API tests (P07)
├── tools/                  capacity.py (P07), measure.py (P08), race_http.py + guard_experiment.py (P09), burst.py (P10)
└── test_booking_service.py 8 booking tests
```

Open `docs/diagrams.drawio` at <https://app.diagrams.net> (File → Open from → Device), or with
the draw.io extension in VS Code.
