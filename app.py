"""Serve the bounded React issue triage workspace."""

import json
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from scripts.evaluate_retrieval import _brief, _rank
from scripts.issue_rules import Label, rule_label
from scripts.react_search import ReactSearch

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
CORPUS = json.loads((ROOT / "data" / "demo-passages.json").read_text(encoding="utf-8"))
EXCERPTS = {key: value["excerpt"] for key, value in CORPUS.items()}
SEARCH = ReactSearch(ROOT / "data" / "react-corpus.json")


class LimitTriageBody:
    """Bound the JSON body before validation, including streamed requests."""

    def __init__(self, application: ASGIApp) -> None:
        self.application = application

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["path"] != "/api/triage"
            or scope["method"] != "POST"
        ):
            await self.application(scope, receive, send)
            return

        received = 0

        async def checked_receive() -> Message:
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > 48_000:
                raise HTTPException(
                    status_code=413, detail="The request body is too large."
                )
            return message

        await self.application(scope, checked_receive, send)


app = FastAPI(title="IssueLens", version="0.1.0")
app.add_middleware(LimitTriageBody)
app.mount("/assets", StaticFiles(directory=WEB), name="assets")
app.mount(
    "/results",
    StaticFiles(directory=ROOT / "results" / "classification"),
    name="results",
)


class Issue(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=3500)


class Evidence(BaseModel):
    excerpt: str
    source: str
    attribution: str = "React documentation contributors"
    license_url: str = "https://creativecommons.org/licenses/by/4.0/"


class Triage(BaseModel):
    label: Label
    classifier: Literal["keyword_rules"] = "keyword_rules"
    status: Literal["evidence_found", "abstained"]
    evidence: Evidence | None = None
    related_documents: list[Evidence] = Field(default_factory=list)
    human_review_required: Literal[True] = True


@app.exception_handler(RequestValidationError)
async def invalid_issue(
    _request: Request, _error: RequestValidationError
) -> JSONResponse:
    """Return a fixed error without echoing submitted issue content."""
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Provide a title of 1–240 characters and up to 3,500 characters of description."
        },
    )


@app.get("/", include_in_schema=False)
def workspace() -> FileResponse:
    """Open the triage workspace."""
    return FileResponse(
        WEB / "index.html",
        headers={
            "Content-Security-Policy": "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'"
        },
    )


@app.get("/health")
def health() -> dict[str, str]:
    """Confirm the application and bundled evidence loaded."""
    return {"status": "ok"}


@app.post("/api/triage", response_model=Triage)
def triage(issue: Issue) -> Triage:
    """Suggest a label and return a pinned excerpt when the question is supported."""
    text = "\n".join(part for part in (issue.title, issue.description) if part)
    ranked = _rank(text, EXCERPTS)
    key = _brief(text, ranked)
    matches = SEARCH.search(text)
    return Triage(
        label=rule_label(text),
        status="evidence_found" if key else "abstained",
        evidence=Evidence(**CORPUS[key]) if key else None,
        related_documents=[
            Evidence(excerpt=match["excerpt"], source=match["source"])
            for match in matches
            if key is None or match["source"] != CORPUS[key]["source"]
        ],
    )
