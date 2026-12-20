"""FastAPI service: POST /triage takes one enquiry and returns intent, fields and a reply draft.

n8n calls this with an X-API-Key header. Callers without the key (the public demo page)
are limited to DEMO_DAILY_LIMIT requests per IP per day to protect the free Groq quota.
"""
import os
import time
from collections import defaultdict
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse

from triage import rules
from triage.llm import DEFAULT_MODEL, Usage, get_client
from triage.llm_triage import triage_llm
from triage.schema import Enquiry, Triage

API_KEY = os.getenv("API_KEY", "")
DEMO_DAILY_LIMIT = int(os.getenv("DEMO_DAILY_LIMIT", "20"))
STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Lead Triage API", version="1.0.0",
              description="Classifies real-estate enquiries (English/Arabic), extracts lead details and drafts a reply for human approval.")
_client = None
_demo_counts: dict[tuple[str, date], int] = defaultdict(int)


def llm_client():
    global _client
    if _client is None and os.getenv("GROQ_API_KEY"):
        _client = get_client()
    return _client


class TriageResponse(Triage):
    model: str
    latency_ms: int


@app.get("/health")
def health():
    return {"status": "ok", "llm": bool(os.getenv("GROQ_API_KEY")), "model": DEFAULT_MODEL}


@app.post("/triage", response_model=TriageResponse)
def triage(enq: Enquiry, request: Request, x_api_key: str | None = Header(None)):
    if not (API_KEY and x_api_key == API_KEY):
        ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0]
        key = (ip, date.today())
        if _demo_counts[key] >= DEMO_DAILY_LIMIT:
            raise HTTPException(429, f"Demo limit of {DEMO_DAILY_LIMIT} enquiries a day reached. Try again tomorrow.")
        _demo_counts[key] += 1
    start = time.perf_counter()
    client = llm_client()
    if client is None:
        result = rules.triage_rules(enq)
        model = "rules"
    else:
        result = triage_llm(enq, client, Usage())
        model = DEFAULT_MODEL if result.method == "llm" else "rules"
    return TriageResponse(**result.model_dump(), model=model,
                          latency_ms=int((time.perf_counter() - start) * 1000))


@app.get("/", response_class=HTMLResponse)
def demo_page():
    return (STATIC / "index.html").read_text(encoding="utf-8")
