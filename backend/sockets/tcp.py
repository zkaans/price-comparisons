import json
import logging
import socket
from queue import Full, Queue
from secrets import compare_digest
from threading import Event as Stop
from threading import Thread

from backend.config import Settings
from backend.schemas import Event

LIMIT = 8192


class TCPServer(Thread):
    """One bounded local connection at a time, multiple frames per stream."""

    def __init__(self, settings: Settings, events: Queue):
        super().__init__()
        self.stop_requested = Stop()
        self.events = events
        self.secret = settings.tcp_shared_secret.get_secret_value().encode()
        self.listener = socket.create_server((settings.tcp_host, settings.tcp_port))
        self.port = self.listener.getsockname()[1]
        self.listener.settimeout(0.2)

    def process(self, frame: bytes) -> bytes:
        try:
            obj = json.loads(frame.decode("utf8"))
            if not isinstance(obj, dict):
                raise ValueError
            secret = obj.pop("secret", "")
            if not isinstance(secret, str) or not compare_digest(
                secret.encode(), self.secret
            ):
                return b"denied\n"
            self.events.put_nowait(Event.model_validate(obj))
            return b"queued\n"
        except Full:
            return b"busy\n"
        except (ValueError, TypeError, RecursionError, OverflowError):
            return b"invalid\n"

    def serve(self, client: socket.socket):
        client.settimeout(2)
        pending = bytearray()
        while not self.stop_requested.is_set():
            chunk = client.recv(4096)
            if not chunk:
                return
            pending.extend(chunk)
            while b"\n" in pending:
                frame, _, pending = pending.partition(b"\n")
                if len(frame) > LIMIT:
                    client.sendall(b"too_large\n")
                    return
                client.sendall(self.process(frame))
            if len(pending) > LIMIT:
                client.sendall(b"too_large\n")
                return

    def run(self):
        with self.listener:
            while not self.stop_requested.is_set():
                try:
                    client, _ = self.listener.accept()
                    with client:
                        self.serve(client)
                except TimeoutError:
                    continue
                except OSError:
                    logging.getLogger("uvicorn.error").warning(
                        "TCP connection interrupted"
                    )

    def stop(self):
        self.stop_requested.set()
        self.join()
