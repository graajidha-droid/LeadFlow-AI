import json
import os
import sqlite3
import time
from collections import deque

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from .models import Event, Incoming, Instagram, Strict, Website, normalize
from .qualification import ROOT, Gemini, Offline
from .workflow import CRM

app = FastAPI(docs_url=None, redoc_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
crm = CRM(
    os.getenv("CRM_PATH", str(ROOT / "crm.sqlite")),
    Gemini(os.getenv("PROMPT_VERSION", "v2"))
    if os.getenv("GEMINI_API_KEY")
    else Offline(),
)
hits = deque()


@app.middleware("http")
async def local(request: Request, next_call):
    if request.client.host not in (
        "127.0.0.1",
        "::1",
        "testclient",
    ) or request.headers.get("origin") not in (
        None,
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ):
        return JSONResponse({"detail": "Local access only"}, 403)
    if request.method == "POST":
        t = time.monotonic()
        while hits and t - hits[0] > 60:
            hits.popleft()
        if len(hits) >= 30:
            return JSONResponse({"detail": "Wait a minute before retrying"}, 429)
        hits.append(t)
    return await next_call(request)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "Check your message, email, phone and handle."}, 422)


@app.exception_handler(ValueError)
async def conflict(request, exc):
    return JSONResponse({"detail": "Invalid lead, review or transition"}, 409)


@app.exception_handler(sqlite3.Error)
async def failed(request, exc):
    return JSONResponse({"detail": "Database unavailable. Retry the same event."}, 503)


@app.get("/api/state")
def state():
    path = ROOT / "evaluation/results/results.json"
    return dict(
        **crm.snapshot(),
        evaluation=json.loads(path.read_text(encoding="utf8"))
        if path.exists()
        else None,
    )


@app.post("/api/events")
def receive(payload: Instagram | Website):
    return crm.process(normalize(payload))


class Reply(Event):
    message: str = Field(min_length=1)


@app.post("/api/reply/{id}")
def reply(id: str, payload: Reply):
    lead = next((l for l in crm.snapshot()["leads"] if l["id"] == id), None)
    if not lead:
        raise ValueError()
    return crm.process(Incoming(**payload.model_dump(), source=lead["source"]), id)


class Review(Strict):
    notes: str = Field(min_length=1)
    resolve: bool


@app.post("/api/reviews/{id}")
def review(id: int, payload: Review):
    crm.review(id, payload.notes, payload.resolve)


@app.post("/api/expire")
def expire():
    from .models import now

    for l in crm.snapshot()["leads"]:
        if (
            l["status"] == "Awaiting Clarification"
            and l["deadline"] <= now().isoformat()
        ):
            crm.process(
                Incoming(
                    source=l["source"],
                    message="Window elapsed",
                    event_id="expiry-" + l["id"],
                ),
                l["id"],
                True,
            )


if (ROOT / "frontend/dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "frontend/dist", html=True))
