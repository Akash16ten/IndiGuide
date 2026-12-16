"""The IndiGuide API.

Run from the repository root:

    uvicorn backend.main:app --reload
"""

import sys
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts import rag


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the index once at startup and share one HTTP client.

    Re-opening a connection to Ollama on every request would add a handshake
    to every answer, so the client is created once and reused.
    """
    try:
        app.state.chunk_count = rag.load()
    except rag.IndexMissing as exc:
        app.state.chunk_count = 0
        app.state.load_error = str(exc)
        print(f"\nStartup warning: {exc}\n")
    else:
        app.state.load_error = None
        print(f"Loaded {app.state.chunk_count} chunks.")

    app.state.client = httpx.AsyncClient(timeout=120)
    yield
    await app.state.client.aclose()


app = FastAPI(title="IndiGuide", lifespan=lifespan)

# The browser blocks a page on one origin from reading a response from
# another unless the server allows it. These are the Vite dev server origins.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_methods=["POST", "GET"],
    allow_headers=["Content-Type"],
)


class QuestionRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    scheme: str | None = None


@app.get("/schemes")
async def list_schemes():
    """Which schemes are in the index, for the dropdown in the UI."""
    if app.state.load_error:
        raise HTTPException(status_code=503, detail=app.state.load_error)
    return {"schemes": rag.schemes_available()}


@app.post("/ask")
async def ask_question(req: QuestionRequest):
    if app.state.load_error:
        raise HTTPException(status_code=503, detail=app.state.load_error)
    try:
        return await rag.answer_question(
            req.question, scheme=req.scheme, client=app.state.client
        )
    except rag.LLMUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
