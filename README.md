# IndiGuide

Ask plain-English questions about Indian government schemes and get answers
written from the official scheme pages, with a link back to the exact section
each answer came from.

It is a RAG (Retrieval-Augmented Generation) system: the question is matched
against chunks of the official text first, and only those chunks are given to
the language model. The model is told to answer from them and to say so when
the answer is not there.

## What "verified documents" means here

Every document carries a provenance record, and three things are checked by
code rather than asserted by hand (`scripts/provenance.py`):

1. **Origin** — the page was fetched over HTTPS from an official Indian
   government domain (`.gov.in` / `.nic.in`). Anything else is recorded as
   `official_domain: false` and is not presented as official.
2. **Integrity** — the exact text used to build the index is hashed with
   SHA-256 and the hash is stored beside it.
3. **Freshness** — re-running the scraper hashes the page again and compares.
   A silently edited page shows up as `CHANGED`, so the index can be rebuilt.

Run the checks at any time:

```bash
python scripts/scraper.py --verify
```

This does **not** mean a human has fact-checked the content. It means you can
prove which official page each sentence came from, when it was downloaded, and
that it has not been altered since.

## Schemes covered

Schemes are configured in `scripts/schemes.py`. SIRE is populated and working;
the other entries are configured but their URLs have not been confirmed yet
(`confirmed: false`). Check and download them with:

```bash
python scripts/scraper.py --check     # which URLs actually resolve
python scripts/scraper.py --all       # download the ones that do
```

Adding a scheme means adding one entry to that file and re-running the
pipeline. Nothing else changes.

## How it works

```
scripts/schemes.py          which schemes, and their official URLs
        |
        |  scripts/scraper.py   requests + BeautifulSoup, records provenance
        v
data/raw/<scheme>.json      page text + origin, hash, fetch date
        |
        |  scripts/clean.py     trims nav/footer, splits into named sections
        v
data/clean/<scheme>.json
        |
        |  scripts/embed.py     500-char chunks, 100-char overlap,
        |                       all-MiniLM-L6-v2 -> 384 dimensions
        v
vectorstore/index.faiss     the vectors   (position N = chunk N)
vectorstore/chunks.json     the text + provenance of each chunk

Question -> POST /ask -> embed question -> FAISS top-6 (optionally filtered
         to one scheme) -> prompt -> Gemma 2B via Ollama -> {answer, sources}
```

`sources` is a list of citations, one per section used:

```json
{
  "scheme": "SERB International Research Experience (SIRE)",
  "section": "Eligibility",
  "url": "https://serb.gov.in/page/sire",
  "fetched_at": "2026-12-16T07:38:08+00:00",
  "official_domain": true
}
```

## Why the API is async

The slow part of a request is waiting for the language model, which can take
seconds. With `async def` and an `httpx.AsyncClient`, the server can start
other requests during that wait instead of sitting idle.

Retrieval (encoding the question and searching FAISS) is CPU work, so it would
block the event loop if awaited directly. It runs in a worker thread via
`anyio.to_thread.run_sync`, which is what makes the async real rather than
cosmetic.

Measured against a stub model that sleeps exactly 1 second: three concurrent
requests complete in ~1.0s, where a blocking server takes ~3.0s.

## API

| Endpoint | Purpose |
|---|---|
| `GET /schemes` | schemes currently in the index |
| `POST /ask` | `{"question": "...", "scheme": "sire"}` — `scheme` is optional |

Errors are explicit: `503` if the index has not been built or if Ollama cannot
be reached, `422` if the question is missing or too short.

## Run locally

Prerequisite: [Ollama](https://ollama.com) installed and running.

```bash
ollama pull gemma:2b

git clone https://github.com/Akash16ten/IndiGuide.git
cd IndiGuide
pip install -r requirements.txt

# Build the index (required once; vectorstore/ is a build artifact, not committed)
python scripts/scraper.py --all      # or skip: data/raw/sire.json ships with the repo
python scripts/clean.py
python scripts/embed.py

# Backend — from the repository root
uvicorn backend.main:app --reload

# Frontend — in a second terminal
cd frontend && npm install && npm run dev
```

## Project structure

```
IndiGuide/
├── scripts/
│   ├── schemes.py      which schemes to cover
│   ├── provenance.py   the origin / integrity / freshness checks
│   ├── scraper.py      download pages  (--check --all --scheme --verify)
│   ├── clean.py        trim and split into sections
│   ├── embed.py        chunk, embed, write the FAISS index
│   ├── rag.py          retrieve + generate (async)
│   └── query.py        show retrieved chunks only, no LLM
├── backend/main.py     FastAPI: GET /schemes, POST /ask
├── frontend/           React + Vite UI
├── data/raw/           downloaded pages + provenance
└── vectorstore/        built index (gitignored)
```

## Known limitations

- `data/raw/sire.json` was imported from the original download, so its
  `fetched_at` is null and `--verify` flags it. Re-run the scraper to fix.
- Chunks are cut by character count, not by sentence; the 100-character
  overlap reduces but does not remove mid-sentence splits.
- Retrieval always returns the top 6 chunks, with no relevance threshold, so
  an off-topic question still retrieves something.
- No evaluation set yet: retrieval accuracy and answer quality are not
  measured.
- Gemma 2B is small and can still misread the context.
- Nothing re-scrapes on a schedule; freshness is checked only when you run it.

## Roadmap

- [ ] Confirm the remaining scheme URLs and index them
- [ ] Sentence-aware chunking
- [ ] A small question set to measure retrieval accuracy
- [ ] A distance threshold so off-topic questions return nothing
- [ ] Hindi support

## License

MIT
