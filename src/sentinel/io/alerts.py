"""Optional, non-blocking local webhook and system-command alert outputs."""

import json
import logging
import queue
import subprocess
import threading
from dataclasses import asdict, is_dataclass
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

log = logging.getLogger(__name__)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, _request, _response, _code, _message, _headers, _new_url):
        return None


def post_local_webhook(url, payload):
    request = Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    opener = build_opener(ProxyHandler({}), _NoRedirect())
    with opener.open(request, timeout=2.0):
        pass


class AlertDispatcher:
    def __init__(self, webhook_url=None, command=None, levels=None, event_types=None):
        self.webhook_url = webhook_url or None
        self.command = list(command or [])
        self.levels = set(("ATTENTION", "ALERTE") if levels is None else levels)
        self.event_types = set(event_types or ())
        self.pending = queue.Queue(maxsize=64)
        self.worker = None
        if self.webhook_url or self.command:
            self.worker = threading.Thread(target=self._run, name="sentinel-alerts", daemon=True)
            self.worker.start()

    def emit(self, event):
        if not self.worker:
            return False
        payload = asdict(event) if is_dataclass(event) else dict(event)
        if payload.get("level") not in self.levels:
            return False
        if self.event_types and payload.get("type") not in self.event_types:
            return False
        try:
            self.pending.put_nowait(payload)
            return True
        except queue.Full:
            log.warning("Alert output queue is full; dropping event %s", payload.get("type"))
            return False

    def _run(self):
        while True:
            payload = self.pending.get()
            try:
                if payload is None:
                    return
                if self.webhook_url:
                    post_local_webhook(self.webhook_url, payload)
                if self.command:
                    serialized = json.dumps(payload, ensure_ascii=False)
                    subprocess.run(
                        [*self.command, serialized],
                        shell=False,
                        check=False,
                        timeout=5.0,
                        capture_output=True,
                    )
            except (OSError, URLError, subprocess.SubprocessError, ValueError) as exc:
                log.warning("Optional alert output failed: %s", exc)
            finally:
                self.pending.task_done()

    def close(self):
        if self.worker:
            self.pending.put(None)
            self.worker.join(timeout=7.0)
