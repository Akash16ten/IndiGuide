# IndiGuide

A small RAG (Retrieval-Augmented Generation) app that answers questions about the
**SERB International Research Experience (SIRE)** scheme, using text taken from the
official SERB page. Ask in plain English, get an answer written from the retrieved text,
plus the names of the sections it came from.

Currently it covers **one scheme (SIRE)** only.

## How it works

```
SERB SIRE web page
      |  scripts/scraper_sire.py   (requests + BeautifulSoup)
      v
data/sire_page.txt  (raw text)
      |  scripts/clean_sire.py     (keeps 6 sections, tags them)
      v
data/sire_clean.txt
      |  scripts/embed_sire.py     (500-character chunks, no overlap,
      |                             all-MiniLM-L6-v2 embeddings, FAISS IndexFlatL2)
      v
vectorstore/sire.index + sire_metadata.json   (13 chunks)

Question -> FastAPI POST /ask -> embed question -> FAISS top-6 chunks
         -> prompt -> Gemma 2B via Ollama -> {answer, sources} -> React UI
```

`sources` is the list of section names of the retrieved chunks (for example
`Eligibility`). It is not a sentence-level citation.

## Tech stack

| Part | Tool |
|------|------|
| Scraping | requests, BeautifulSoup |
| Embeddings | SentenceTransformers (`all-MiniLM-L6-v2`) |
| Vector search | FAISS (`IndexFlatL2`) |
| LLM | Gemma 2B (`gemma:2b`) served locally by Ollama |
| Backend | FastAPI |
| Frontend | React + Vite |

## Run locally

Prerequisite: [Ollama](https://ollama.com) installed and running.

```bash
ollama pull gemma:2b

git clone https://github.com/Akash16ten/IndiGuide.git
cd IndiGuide
pip install -r requirements.txt

# Optional: rebuild the data and index (a prebuilt index is already in vectorstore/)
python scripts/scraper_sire.py
python scripts/clean_sire.py
python scripts/embed_sire.py

# Backend: run from the repository root
uvicorn backend.main:app --reload

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

The frontend calls the backend at `http://127.0.0.1:8000/ask`.

## Project structure

```
IndiGuide/
├── scripts/
│   ├── scraper_sire.py   # downloads the SIRE page text
│   ├── clean_sire.py     # keeps and tags the six sections
│   ├── embed_sire.py     # chunks, embeds, writes the FAISS index
│   ├── query_sire.py     # CLI: show top-3 matching chunks (no LLM)
│   └── rag_sire.py       # answer_question(): retrieve + generate
├── backend/main.py       # FastAPI app with POST /ask
├── frontend/             # React UI
├── data/                 # raw and cleaned text
└── vectorstore/          # FAISS index + chunk metadata
```

## Known limitations

- Only one scheme; the data was scraped once and is not refreshed automatically.
- Fixed 500-character chunks with no overlap can cut sentences in half.
- Some website menu text ends up in the last chunks.
- No evaluation yet: answer quality, retrieval accuracy and speed have not been measured.
- Gemma 2B can still give wrong or incomplete answers.
- If Ollama is not running, `/ask` fails with a server error.

## Roadmap

- [ ] Add more schemes
- [ ] Sentence-aware chunking with overlap
- [ ] Small test set to measure retrieval and answer quality
- [ ] Clearer errors from the backend when the LLM is unreachable
- [ ] Hindi support

## License

MIT
