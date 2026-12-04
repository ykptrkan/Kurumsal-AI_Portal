"""Tek model için sorgu önceliği ve süreli sohbet kayıtları."""
import threading
import time
from contextlib import contextmanager
from uuid import uuid4


class Scheduler:
    def __init__(self, interval=0.1, ttl=30):
        self.condition = threading.Condition()
        self.interval = interval
        self.ttl = ttl
        self.leases = {}
        self.busy = False
        self.queries = 0
        self.next_background = 0
        self.throttled_batches = 0

    def active(self):
        now = time.monotonic()
        self.leases = {key: until for key, until in self.leases.items() if until > now}
        return bool(self.leases)

    def lease(self, action, token=None):
        with self.condition:
            self.active()
            if action == "acquire":
                token = uuid4().hex
                self.leases[token] = time.monotonic() + self.ttl
                self.next_background = time.monotonic() + self.interval
            elif action == "renew" and token in self.leases:
                self.leases[token] = time.monotonic() + self.ttl
            elif action == "release":
                self.leases.pop(token, None)
            else:
                raise ValueError("Geçersiz öncelik kaydı")
            self.condition.notify_all()
            return token

    @contextmanager
    def slot(self, query=False):
        with self.condition:
            if query:
                self.queries += 1
            try:
                while True:
                    active = self.active()
                    delay = self.next_background - time.monotonic() if active and not query else 0
                    if not self.busy and (query or self.queries == 0) and delay <= 0:
                        self.busy = True
                        throttled = active and not query
                        break
                    self.condition.wait(timeout=max(0.001, min(0.1, delay)) if delay > 0 else 0.1)
            finally:
                if query:
                    self.queries -= 1
        try:
            yield throttled
        finally:
            with self.condition:
                self.busy = False
                if throttled:
                    self.throttled_batches += 1
                    self.next_background = time.monotonic() + self.interval
                self.condition.notify_all()
