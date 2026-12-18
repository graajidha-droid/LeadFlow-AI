"""Session isolation and resource limits specific to the Streamlit demo."""

from collections import deque
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic
from uuid import uuid4

from .models import Incoming, now
from .qualification import Gemini, Offline
from .workflow import CRM


class Window:
    def __init__(self, limit, seconds):
        self.limit = limit
        self.seconds = seconds
        self.times = deque()
        self.lock = Lock()

    def allow(self):
        with self.lock:
            current = monotonic()
            while self.times and current - self.times[0] >= self.seconds:
                self.times.popleft()
            if len(self.times) >= self.limit:
                return False
            self.times.append(current)
            return True


# Module globals are shared across sessions in one Streamlit process.
logins = Window(30, 60)
minute = Window(10, 60)
day = Window(100, 86400)


class DemoGemini(Gemini):
    def __init__(self, key):
        super().__init__("v2", api_key=key)
        self.attempts = Window(12, 3600)
        self.limited = False

    def generate(self, data, repair):
        # Gemini.__call__ invokes generate for each attempt, including repair.
        self.limited = True
        if not (self.attempts.allow() and minute.allow() and day.allow()):
            raise RuntimeError("Demo quota reached")
        self.limited = False
        return super().generate(data, repair)


class Workspace:
    def __init__(self, key):
        self.directory = TemporaryDirectory(prefix="leadflow-")
        extractor = DemoGemini(key) if key else Offline()
        self.crm = CRM(Path(self.directory.name) / "session.sqlite", extractor)
        self.writes = Window(12, 60)
        self.event_id = uuid4().hex
        self.current = None
        self.total = 0

    def close(self):
        if isinstance(self.crm.extract, DemoGemini):
            self.crm.extract.client.close()
        self.directory.cleanup()

    def submit(self, event, lead_id=None):
        if event.event_id != self.event_id:
            return
        result = self.crm.process(event, lead_id)
        self.current = result["lead"]["id"]
        self.event_id = uuid4().hex

    def expire(self):
        for lead in self.crm.snapshot()["leads"]:
            if (
                lead["status"] == "Awaiting Clarification"
                and lead["deadline"] <= now().isoformat()
            ):
                event = Incoming(
                    source=lead["source"],
                    message="Window elapsed",
                    event_id="expiry-" + lead["id"],
                )
                self.crm.process(event, lead["id"], expire=True)
