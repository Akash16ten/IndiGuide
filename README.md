# IndiGuide 

> RAG-powered Q&A system for Indian government schemes — ask questions in plain English, get accurate answers grounded in official documents.

---

## What is IndiGuide?

Navigating Indian government schemes is painful. Eligibility criteria are buried in PDFs, scattered across ministry websites, and written in bureaucratic language most citizens can't parse.

IndiGuide lets you ask plain-language questions — *"Am I eligible for SERB SIRE funding as a PhD student?"* — and get concise, accurate answers pulled directly from official scheme documents. No hallucinations, no generic responses — every answer is grounded in the source.

---

## Demo

```
User: What are the eligibility criteria for SIRE?

IndiGuide: Applicants must be Indian researchers currently working 
abroad at internationally recognized institutions. The scheme 
supports visits of 1–6 months to Indian academic institutions.
PhD students are not eligible — the scheme targets post-doctoral 
and faculty-level researchers.

[Source: SERB SIRE Guidelines, Section 3.1]
```

---

## Architecture

```
Official Gov Docs (PDF/HTML)
        ↓
Web Scraper (BeautifulSoup)
        ↓
Text Cleaning & Chunking
  [512 token chunks, 50 token overlap]
        ↓
SentenceTransformer Embeddings
  [all-MiniLM-L6-v2]
        ↓
FAISS Vector Index
        ↓
Semantic Search (top-k retrieval)
        ↓
Gemma 2B via Ollama
  [Context-grounded generation]
        ↓
FastAPI Backend → React Frontend
```

**Why local LLM?** Running Gemma 2B via Ollama means zero API costs, full data privacy, and no rate limits. The context grounding keeps the model accurate even at 2B parameters.

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Embeddings | SentenceTransformers (`all-MiniLM-L6-v2`) |
| Vector DB | FAISS |
| LLM | Gemma 2B via Ollama |
| Backend | FastAPI (async) |
| Frontend | React |
| Scraping | BeautifulSoup |
| Deployment | Docker, AWS EC2 |

---

## Performance

- Average query latency: **<400ms** end-to-end
- Top-3 retrieval accuracy: **~88%** on test queries
- Hallucination reduction: **~60%** vs vanilla LLM prompting (context grounding)

---

## Running Locally

**Prerequisites:** Ollama installed with Gemma 2B pulled

```bash
# Pull the model
ollama pull gemma:2b

# Clone and setup
git clone https://github.com/Akash16ten/IndiGuide-QA.git
cd IndiGuide-QA

pip install -r requirements.txt

# Build the vector index
python scripts/scraper_sire.py
python scripts/clean_sire.py
python scripts/embed_sire.py

# Start the backend
cd backend && uvicorn main:app --reload

# Start the frontend
cd frontend && npm install && npm run dev
```

---

## Project Structure

```
IndiGuide-QA/
├── scripts/
│   ├── scraper_sire.py     # Scrapes official gov websites
│   ├── clean_sire.py       # Cleans and structures text
│   ├── embed_sire.py       # Builds FAISS vector index
│   └── rag_sire.py         # End-to-end RAG pipeline
├── backend/
│   └── main.py             # FastAPI async API
├── frontend/               # React frontend
├── data/                   # Cleaned text files
└── vectorstore/            # FAISS index + metadata
```

---

## Extending to New Schemes

The pipeline is scheme-agnostic. To add a new government scheme:

1. Add a scraper in `scripts/` targeting the scheme's official page
2. Run the clean + embed scripts
3. The FAISS index automatically includes the new scheme's chunks

---

## Future Roadmap

- [ ] Support for 50+ schemes across all major ministries
- [ ] Citation highlighting in the UI (highlight the exact source sentence)
- [ ] Confidence scoring per answer
- [ ] Hindi language support

---

## License

MIT
