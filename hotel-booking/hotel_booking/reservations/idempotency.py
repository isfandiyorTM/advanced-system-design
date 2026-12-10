"""P11: idempotency keys - so a booking that is sent twice is made once."""
from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class KeyClaim:
    """What the server found when it tried to claim a key.

      claimed = True     nobody had used this key: this is a new request, so do the work
      claimed = False    the key is already there, with the hash and the answer stored under it
    """
    claimed: bool
    stored_hash: str | None = None
    stored_reservation_id: str | None = None


class IdempotencyStore(Protocol):
    """The store of idempotency keys.

    It lives in the Reservations module, next to the reservations themselves, for one reason: the
    key and the booking must be written in the SAME transaction, and two modules holding two
    database connections cannot promise that.
    """

    def claim(self, key: str, request_hash: str) -> KeyClaim:
        """Try to claim the key. The key is the primary key of its table, so a second claim collides
        in the database - which also makes two SIMULTANEOUS attempts safe: the second waits for the
        first transaction to finish before it finds out."""
        ...

    def complete(self, key: str, reservation_id: str) -> None:
        """The booking succeeded: record which reservation this key produced."""
        ...

    def release(self, key: str) -> None:
        """The booking was refused, so the key must not stay behind: a later attempt has to be free
        to try again."""
        ...


class InMemoryIdempotencyStore:
    """Keeps idempotency keys in a dictionary, the way InMemoryReservationStore keeps reservations in
    a list. The tests use it; the real app uses PostgresIdempotencyStore."""

    def __init__(self) -> None:
        # key -> (request hash, reservation id once the booking is made)
        self._keys: dict[str, tuple[str, str | None]] = {}
        # Keys claimed by a booking that has not finished yet.
        self._in_progress: set[str] = set()
        # Checking and adding under one lock is this store's version of the primary key: two
        # simultaneous claims cannot both succeed. And like PostgreSQL, where a second INSERT of the
        # same key waits for the first transaction to end, a second claim WAITS while the first
        # booking is still in progress - otherwise it would answer before there is a reservation id.
        self._changed = threading.Condition()

    def claim(self, key: str, request_hash: str) -> KeyClaim:
        with self._changed:
            while key in self._in_progress:
                self._changed.wait()
            if key in self._keys:
                stored_hash, stored_reservation_id = self._keys[key]
                return KeyClaim(False, stored_hash, stored_reservation_id)
            self._keys[key] = (request_hash, None)
            self._in_progress.add(key)
            return KeyClaim(True)

    def complete(self, key: str, reservation_id: str) -> None:
        with self._changed:
            self._keys[key] = (self._keys[key][0], reservation_id)
            self._in_progress.discard(key)
            self._changed.notify_all()

    def release(self, key: str) -> None:
        with self._changed:
            self._keys.pop(key, None)
            self._in_progress.discard(key)
            self._changed.notify_all()
