"""P12: where a read goes - the primary or the replica.

The primary takes every write and always has the latest answer. The replica copies the primary a
moment later (docs/replica-lag.md) and takes the reads that may be a moment old. Writes, and every
check inside a write (P09's pre-check, P11's key), always run on the primary.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable

from hotel_booking.reservations import BookingService

# Tells the client (and me, in the lab) which database answered a read. Diagnostic only.
READ_FROM_HEADER = "Hotel-Read-From"


class ReadFrom(Enum):
    """The two databases a read can go to."""

    REPLICA = "replica"
    PRIMARY = "primary"


@dataclass(frozen=True)
class ReadAnswer:
    """What a read answered, and which database actually answered it: the wiring may send a read to
    the primary when the replica cannot be reached."""

    result: Any
    read_from: ReadFrom


# Runs one read on the database it was asked for. main.py decides what the two databases are.
ReadWork = Callable[[ReadFrom, Callable[[BookingService], Any]], ReadAnswer]
