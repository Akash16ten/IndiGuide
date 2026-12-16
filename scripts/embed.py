"""Chunks every cleaned scheme and builds the FAISS index.

    python scripts/embed.py

Writes vectorstore/index.faiss (the vectors) and vectorstore/chunks.json
(the text of each chunk plus where it came from). Position N in the index is
chunk N in the JSON -- that is how a search result turns back into text.
"""

import json
import sys
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

BASE_DIR = Path(__file__).resolve().parent.parent
CLEAN_DIR = BASE_DIR / "data" / "clean"
VECTOR_DIR = BASE_DIR / "vectorstore"

MODEL_NAME = "all-MiniLM-L6-v2"
CHUNK_SIZE = 500      # characters
CHUNK_OVERLAP = 100   # characters repeated from the end of the previous chunk


def chunk_text(text):
    """Cut text into overlapping pieces.

    The overlap matters: without it a sentence split across a boundary is in
    neither chunk as a whole, so neither matches the question well.
    """
    step = CHUNK_SIZE - CHUNK_OVERLAP
    pieces = []
    for start in range(0, len(text), step):
        piece = text[start:start + CHUNK_SIZE].strip()
        if len(piece) >= 40:          # skip a tiny leftover tail
            pieces.append(piece)
        if start + CHUNK_SIZE >= len(text):
            break
    return pieces


def build_chunks():
    """Every chunk of every scheme, each carrying its own provenance."""
    files = sorted(CLEAN_DIR.glob("*.json")) if CLEAN_DIR.exists() else []
    if not files:
        return []

    chunks = []
    for path in files:
        doc = json.loads(path.read_text(encoding="utf-8"))
        prov = doc["provenance"]
        for section in doc["sections"]:
            for piece in chunk_text(section["text"]):
                chunks.append({
                    "scheme_id": doc["scheme_id"],
                    "scheme_name": doc["scheme_name"],
                    "section": section["section"],
                    "text": piece,
                    "source_url": prov["final_url"],
                    "fetched_at": prov["fetched_at"],
                    "official_domain": prov["official_domain"],
                })
    return chunks


def main():
    chunks = build_chunks()
    if not chunks:
        print("Nothing in data/clean/. Run the scraper and cleaner first:")
        print("  python scripts/scraper.py --all && python scripts/clean.py")
        return 1

    print(f"Embedding {len(chunks)} chunks with {MODEL_NAME} ...")
    model = SentenceTransformer(MODEL_NAME)
    vectors = model.encode([chunk["text"] for chunk in chunks])
    vectors = np.asarray(vectors, dtype="float32")

    index = faiss.IndexFlatL2(vectors.shape[1])
    index.add(vectors)

    VECTOR_DIR.mkdir(exist_ok=True)
    faiss.write_index(index, str(VECTOR_DIR / "index.faiss"))
    (VECTOR_DIR / "chunks.json").write_text(
        json.dumps(chunks, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    per_scheme = {}
    for chunk in chunks:
        per_scheme[chunk["scheme_id"]] = per_scheme.get(chunk["scheme_id"], 0) + 1
    summary = ", ".join(f"{name}: {count}" for name, count in sorted(per_scheme.items()))
    print(f"Done -- {len(chunks)} chunks, {vectors.shape[1]} dimensions ({summary})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
