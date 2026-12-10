from __future__ import annotations

import queue
import threading

from hotel_booking.notifications import Confirmation, NotificationSender


class EmailNotificationSender:
    """Simulated: counts the emails it would send and needs no network.

    send_seconds makes it as slow as a real mail server. P10 Step 1 turns it up to one second,
    which is how a few-millisecond booking becomes a one-second request.
    """

    def __init__(self, send_seconds: float = 0) -> None:
        self.sent = 0
        self._send_seconds = send_seconds
        self._lock = threading.Lock()

    def send_confirmation(self, confirmation: Confirmation) -> None:
        if self._send_seconds:
            threading.Event().wait(self._send_seconds)
        with self._lock:
            self.sent += 1


class SmsNotificationSender:
    """Simulated, like the email sender."""

    def __init__(self) -> None:
        self.sent = 0

    def send_confirmation(self, confirmation: Confirmation) -> None:
        self.sent += 1


class QueuedNotificationSender:
    """Takes confirmations off the request and gives them to a background worker.

    It keeps the NotificationSender promise, so BookingService cannot tell the difference: the
    booking hands over a Confirmation and carries on. What changes is when the email is sent.
    """

    def __init__(self, sender: NotificationSender, workers: int = 1) -> None:
        self._sender = sender
        self._queue: queue.Queue[Confirmation] = queue.Queue()
        self._workers = [
            threading.Thread(target=self._drain, name=f"notifications-{number}", daemon=True)
            for number in range(workers)
        ]
        for worker in self._workers:
            worker.start()

    def send_confirmation(self, confirmation: Confirmation) -> None:
        """Put the confirmation on the queue and return at once."""
        self._queue.put_nowait(confirmation)

    def _drain(self) -> None:
        while True:
            confirmation = self._queue.get()
            try:
                self._sender.send_confirmation(confirmation)
            except Exception:
                pass  # a confirmation that could not be sent is lost (see Step 6 and ADR-004)
            finally:
                self._queue.task_done()
