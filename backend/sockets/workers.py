import asyncio
import logging
from queue import Queue
from threading import Lock, Thread

from backend.schemas import Event
from backend.services.alerts import NotificationService

from .hub import WebSocketManager


class Counter:
    def __init__(self):
        self._lock = Lock()
        self._value = 0

    def increment(self):
        with self._lock:
            self._value += 1

    @property
    def value(self):
        with self._lock:
            return self._value


class AlertWorker(Thread):
    """Process committed events and hand off socket writes to the main loop."""

    def __init__(
        self,
        events: Queue,
        service: NotificationService,
        hub: WebSocketManager,
        counter: Counter,
    ):
        super().__init__()
        self.events = events
        self.service = service
        self.hub = hub
        self.loop = asyncio.get_running_loop()
        self.counter = counter

    def run(self):
        while True:
            event: Event | None = self.events.get()
            try:
                if event is None:
                    return
                for uid, payload in self.service.claim(event.product_id):
                    asyncio.run_coroutine_threadsafe(
                        self.hub.send(uid, payload), self.loop
                    ).result()
                self.counter.increment()
            except Exception:
                logging.getLogger("uvicorn.error").error(
                    "Event processing failed. Check repository availability."
                )
            finally:
                self.events.task_done()
