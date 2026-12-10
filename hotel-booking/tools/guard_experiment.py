"""P09 Steps 5 and 6: two database sessions book R7 for 12-14 Nov at (almost) the same moment,
with a guard row per room. Every statement is printed with the time it finished.

  python tools/guard_experiment.py lock         Step 5: SELECT ... FOR UPDATE on the guard row
  python tools/guard_experiment.py optimistic   Step 6: optimistic version checking on the guard row

It does what the two psql terminals of the practice do, with real connections to the PostgreSQL in
docker-compose.yml (start it first with docker compose up -d). Maya starts first and holds her
transaction open for one second; Omar starts 0.1 s later. Before each run it removes R7's
reservations for 12-14 Nov and sets the guard row back to version 0.
"""
from __future__ import annotations

import os
import sys
import threading
import time

import psycopg

DSN = f"host=localhost port={os.getenv('HOTEL_DB_PORT', '5432')} dbname=hotel user=hotel password=hotel"
OVERLAP = ("SELECT count(*) FROM reservations WHERE room = 'R7' AND status = 'Confirmed' "
           "AND check_in < '2026-11-14' AND '2026-11-12' < check_out")
INSERT = ("INSERT INTO reservations (id, guest_name, guest_email, room, check_in, check_out, status) "
          "VALUES (%s, %s, %s, 'R7', '2026-11-12', '2026-11-14', 'Confirmed')")
started = time.perf_counter()
print_lock = threading.Lock()


def say(who: str, text: str) -> None:
    with print_lock:
        print(f"{time.perf_counter() - started:5.2f}s  {who:<5} {text}")


def prepare() -> None:
    with psycopg.connect(DSN, autocommit=True) as db:
        # The guard table: one row per room whose only job is to be locked (Reservations owns it).
        db.execute("CREATE TABLE IF NOT EXISTS room_booking_guard ("
                   "room text PRIMARY KEY, version integer NOT NULL DEFAULT 0)")
        db.execute("INSERT INTO room_booking_guard (room) VALUES ('R7'), ('R8') ON CONFLICT DO NOTHING")
        db.execute("UPDATE room_booking_guard SET version = 0")
        db.execute("DELETE FROM reservations WHERE room = 'R7' AND check_in < '2026-11-14' AND '2026-11-12' < check_out")


def book_with_lock(who: str, reservation_id: str, hold_seconds: float) -> None:
    with psycopg.connect(DSN) as db:          # psycopg starts a transaction at the first statement
        say(who, "BEGIN")
        asked = time.perf_counter()
        db.execute("SELECT version FROM room_booking_guard WHERE room = 'R7' FOR UPDATE")
        waited = time.perf_counter() - asked
        say(who, f"SELECT ... FOR UPDATE returned after waiting {waited:.2f}s: {who} holds the lock on R7")
        clashes = db.execute(OVERLAP).fetchone()[0]
        say(who, f"overlap check sees {clashes}")
        if clashes:
            db.rollback()
            say(who, "refuses: Unavailable (nothing inserted)")
            return
        time.sleep(hold_seconds)              # the rest of the booking: the transaction stays open
        db.execute(INSERT, (reservation_id, who, f"{who.lower()}@example.com"))
        say(who, f"INSERT {reservation_id}")
        db.commit()
        say(who, "COMMIT, which releases the lock")


def book_optimistic(who: str, reservation_id: str, hold_seconds: float) -> None:
    attempt = 1
    while True:
        with psycopg.connect(DSN) as db:
            say(who, f"BEGIN (attempt {attempt})")
            version = db.execute("SELECT version FROM room_booking_guard WHERE room = 'R7'").fetchone()[0]
            say(who, f"reads version = {version}   (a plain SELECT: no lock, no wait)")
            clashes = db.execute(OVERLAP).fetchone()[0]
            say(who, f"overlap check sees {clashes}")
            if clashes:
                db.rollback()
                say(who, "refuses: Unavailable (nothing inserted)")
                return
            time.sleep(hold_seconds)
            claimed = db.execute("UPDATE room_booking_guard SET version = version + 1 "
                                 "WHERE room = 'R7' AND version = %s", (version,)).rowcount
            if claimed == 1:
                say(who, f"UPDATE ... WHERE version = {version} matched 1 row: {who} owns the claim")
                db.execute(INSERT, (reservation_id, who, f"{who.lower()}@example.com"))
                say(who, f"INSERT {reservation_id}")
                db.commit()
                say(who, "COMMIT")
                return
            say(who, f"UPDATE ... WHERE version = {version} matched 0 rows: somebody else booked first")
            db.rollback()
            say(who, "ROLLBACK, then try again")
            attempt += 1
            hold_seconds = 0


def main() -> None:
    global started
    mode = sys.argv[1] if len(sys.argv) > 1 else "lock"
    book = book_with_lock if mode == "lock" else book_optimistic
    prepare()
    started = time.perf_counter()
    maya = threading.Thread(target=book, args=("Maya", "R101", 1.0))
    omar = threading.Thread(target=book, args=("Omar", "R102", 0.0))
    maya.start()
    time.sleep(0.1)                           # Omar clicks a moment after Maya
    omar.start()
    maya.join()
    omar.join()
    with psycopg.connect(DSN) as db:
        print(f"Confirmed reservations for R7 on 12-14 Nov: {db.execute(OVERLAP).fetchone()[0]}")


if __name__ == "__main__":
    main()
