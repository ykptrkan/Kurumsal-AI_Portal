"""Yerel LLM üretimi boyunca MiniLM'e süreli öncelik bildirimi."""
import logging
import os
import threading
from contextlib import contextmanager
from functools import wraps

import requests
from .privacy import post_local, provider_allowed

logger = logging.getLogger(__name__)
BASE = "http://127.0.0.1:8766/priority/"


@contextmanager
def chat_priority(enabled=True):
    if not enabled or not os.getenv("PORTAL_WORKSTATION"):
        yield
        return
    token = None
    stop = threading.Event()
    thread = None
    def call(action):
        response = post_local(BASE + action, json={"token": token}, timeout=(1, 2))
        response.raise_for_status()
        return response.json()
    try:
        try:
            token = call("acquire")["token"]
            def renew():
                while not stop.wait(10):
                    try:
                        call("renew")
                    except requests.RequestException:
                        logger.warning("MiniLM sohbet önceliği yenilenemedi; süre sonunda kalkacak.")
                        return
            thread = threading.Thread(target=renew, daemon=True)
            thread.start()
        except (requests.RequestException, KeyError, ValueError):
            logger.warning("MiniLM öncelik servisine ulaşılamadı; sohbet devam ediyor.")
        yield
    finally:
        stop.set()
        if thread:
            thread.join(timeout=4)
        if token:
            try:
                call("release")
            except requests.RequestException:
                logger.warning("MiniLM öncelik kaydı süre sonunda kaldırılacak.")


def prioritize(stream=False):
    def decorate(method):
        if stream:
            @wraps(method)
            def wrapped(self, *args, **kwargs):
                with chat_priority(self.provider_name == "ollama" and provider_allowed(self.provider_name, self.api_url)):
                    yield from method(self, *args, **kwargs)
        else:
            @wraps(method)
            def wrapped(self, *args, **kwargs):
                with chat_priority(self.provider_name == "ollama" and provider_allowed(self.provider_name, self.api_url)):
                    return method(self, *args, **kwargs)
        return wrapped
    return decorate
