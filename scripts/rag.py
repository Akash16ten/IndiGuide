"""Retrieval-Augmented Generation: find the right chunks, then answer from them.

Used by the API (backend/main.py) and runnable on its own:

    python scripts/rag.py
"""

import json
from pathlib import Path

import anyio
import faiss
import httpx
import numpy as np
from sentence_transformers import SentenceTransformer

BASE_DIR = Path(__file__).resolve().parent.parent
VECTOR_DIR = BASE_DIR / "vectorstore"
INDEX_FILE = VECTOR_DIR / "index.faiss"
CHUNKS_FILE = VECTOR_DIR / "chunks.json"

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "gemma:2b"
TOP_K = 6

_index = None
_chunks = None
_embedder = None


class IndexMissing(RuntimeError):
    """The vector index has not been built yet."""


class LLMUnavailable(RuntimeError):
    """Ollama could not be reached or returned an error."""


def load():
    """Load the index, the chunks and the embedding model once, at startup.

    Doing this here rather than per request keeps the first question from
    paying for a model load, and keeps the request path free of disk reads.
    """
    global _index, _chunks, _embedder

    if not INDEX_FILE.exists() or not CHUNKS_FILE.exists():
        raise IndexMissing(
            "vectorstore/ is empty. Build it with:\n"
            "  python scripts/scraper.py --all\n"
            "  python scripts/clean.py\n"
            "  python scripts/embed.py"
        )

    _index = faiss.read_index(str(INDEX_FILE))
    _chunks = json.loads(CHUNKS_FILE.read_text(encoding="utf-8"))
    if _index.ntotal != len(_chunks):
        raise IndexMissing(
            f"index has {_index.ntotal} vectors but chunks.json has {len(_chunks)} "
            "chunks. They are out of sync -- re-run: python scripts/embed.py"
        )

    _embedder = SentenceTransformer("all-MiniLM-L6-v2")
    return len(_chunks)


def schemes_available():
    """Which schemes are actually in the index right now."""
    seen = {}
    for chunk in _chunks or []:
        seen[chunk["scheme_id"]] = chunk["scheme_name"]
    return [{"id": key, "name": value} for key, value in sorted(seen.items())]


def retrieve(query, scheme=None, k=TOP_K):
    """Find the k chunks closest in meaning to the question.

    This is CPU work (encoding + search), so callers in async code run it in a
    worker thread -- see answer_question below.
    """
    if _index is None:
        raise IndexMissing("retrieve() called before load()")

    vector = np.asarray(_embedder.encode([query]), dtype="float32")

    # When filtering to one scheme, ask for more neighbours first, because
    # some of them will belong to other schemes and get dropped.
    want = k if scheme is None else min(k * 4, _index.ntotal)
    _, positions = _index.search(vector, want)

    found = []
    for position in positions[0]:
        if position < 0:
            continue
        chunk = _chunks[position]
        if scheme and chunk["scheme_id"] != scheme:
            continue
        found.append(chunk)
        if len(found) == k:
            break
    return found


def build_prompt(query, chunks):
    context = "\n\n".join(
        f"[{chunk['scheme_name']} -- section: {chunk['section']}]\n{chunk['text']}"
        for chunk in chunks
    )
    return f"""You are IndiGuide, an assistant that answers questions about Indian government schemes using official scheme documents.

Answer using only the context below. If the context does not contain the
answer, say so plainly instead of guessing. Do not invent eligibility rules,
amounts or deadlines.

Name the scheme and the section you used.

Context:
{context}

Question:
{query}

Answer in clear, simple language, using full sentences."""


def cite(chunks):
    """One citation per source section, in the order first retrieved."""
    citations = []
    seen = set()
    for chunk in chunks:
        key = (chunk["scheme_id"], chunk["section"])
        if key in seen:
            continue
        seen.add(key)
        citations.append({
            "scheme": chunk["scheme_name"],
            "section": chunk["section"],
            "url": chunk["source_url"],
            "fetched_at": chunk["fetched_at"],
            "official_domain": chunk["official_domain"],
        })
    return citations


async def answer_question(query, scheme=None, k=TOP_K, client=None):
    """Answer one question. Safe to call from async code.

    Retrieval is CPU-bound, so it runs in a worker thread; the Ollama call is
    network-bound, so it is awaited. Neither blocks the event loop, which is
    what lets the server handle other requests while this one waits.
    """
    chunks = await anyio.to_thread.run_sync(retrieve, query, scheme, k)
    if not chunks:
        return {
            "answer": "I have nothing indexed for that scheme yet.",
            "sources": [],
        }

    payload = {"model": MODEL, "prompt": build_prompt(query, chunks), "stream": False}

    own_client = client is None
    if own_client:
        client = httpx.AsyncClient(timeout=120)
    try:
        response = await client.post(OLLAMA_URL, json=payload)
    except httpx.RequestError as exc:
        raise LLMUnavailable(
            f"Could not reach Ollama at {OLLAMA_URL}. Is `ollama serve` running? ({exc})"
        ) from exc
    finally:
        if own_client:
            await client.aclose()

    if response.status_code != 200:
        raise LLMUnavailable(
            f"Ollama returned HTTP {response.status_code}. "
            f"Is the model pulled? Try: ollama pull {MODEL}"
        )

    return {
        "answer": response.json().get("response", "").strip(),
        "sources": cite(chunks),
    }


async def _cli():
    count = load()
    print(f"{count} chunks indexed.")
    question = input("Ask a question about an Indian government scheme: ")
    try:
        result = await answer_question(question)
    except LLMUnavailable as exc:
        print(f"\n{exc}")
        return 1

    print("\nANSWER:\n")
    print(result["answer"])
    print("\nSOURCES:")
    for source in result["sources"]:
        print(f"- {source['scheme']} / {source['section']}  {source['url']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(anyio.run(_cli))
