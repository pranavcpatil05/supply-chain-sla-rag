# Supply-Chain SLA & Vendor Risk Decision Engine

A Hybrid RAG + SQL backend built with Python, FastAPI, SQLite, Qdrant, BM25, and Groq LLM. Given a plain-English question about a delayed order, it looks up live order facts from SQLite, retrieves the vendor's exact SLA contract clauses without cross-vendor leakage, and returns a validated penalty and cancellation decision in JSON.

## What Problem It Solves
In supply-chain teams, order values and delay counts sit in a database while penalty rates, grace periods, and cancellation rules sit inside separate vendor PDFs. This API connects both sources in one flow so every penalty calculation is backed by exact SQL numbers and cited contract clauses.

## Architecture
1. **Entity Extraction (Groq LLM):** Pulls `order_id` and vendor references from the user's question.
2. **Structured Data Lookup (SQLite):** Fetches exact `order_value` (INR), `delay_days`, and `historical_breaches`.
3. **Vendor-Filtered Hybrid Search (Qdrant + BM25):** Runs dense vector search (`all-MiniLM-L6-v2`) and sparse keyword search (`BM25Okapi`) strictly filtered to the matched vendor.
4. **RRF Fusion & Cross-Encoder Reranking:** Merges both lists using Reciprocal Rank Fusion (`k=60`) and reranks the top candidates with `cross-encoder/ms-marco-MiniLM-L-6-v2` to keep only the **Top 3** exact clauses.
5. **Grounded Decision Engine (Groq LLM + Pydantic):** Computes penalty/cancellation eligibility, enforces rate caps, attaches exact PDF page/clause citations, and validates the response against the `SLADecision` schema.

## Sample Vendors & Contract Rules
| Vendor | PDF File | Grace Period | Late Penalty | Cancellation Trigger |
| :--- | :--- | :--- | :--- | :--- |
| Bharat Express Logistics | `bharat_express_sla.pdf` | 2 business days | 2%/day after grace (capped at 10%) | Delay > 7 days OR 3+ breaches/quarter |
| Deccan Freight Carriers | `deccan_freight_sla.pdf` | 1 business day | 3%/day after grace (capped at 15%) | Delay > 5 days OR 2+ breaches/quarter |
| Sahyadri Packaging Pvt. Ltd. | `sahyadri_packaging_sla.pdf` | 3 business days | 1.5%/day after grace (capped at 8%) | Delay > 10 days |

## Tech Stack
- **Backend:** Python 3.12, FastAPI, Uvicorn, Pydantic
- **Database:** SQLite
- **RAG & Retrieval:** Qdrant (local), `rank_bm25`, `sentence-transformers` (`all-MiniLM-L6-v2`, `cross-encoder/ms-marco-MiniLM-L-6-v2`), `pypdf`
- **LLM:** Groq API (via `openai` SDK)
- **Containerization:** Docker (`python:3.12-slim` + CPU-only PyTorch)

## Project Structure
```text
supply-chain-sla-rag/
├── app/
│   ├── core/config.py          # Environment & path settings
│   ├── db/database.py          # SQLite queries
│   ├── schemas/sla.py          # Pydantic request/response models
│   ├── services/
│   │   ├── ingestion.py        # PDF chunking, Qdrant & BM25 indexing
│   │   ├── retrieval.py        # Vendor-filtered Hybrid Search + RRF + Reranker
│   │   └── llm_engine.py       # Two-step Groq LLM flow
│   └── main.py                 # FastAPI endpoints
├── data/slas/                  # Vendor SLA contract PDFs
├── scripts/seed_db.py          # SQLite schema & sample data seeding
├── tests/test_pipeline.py      # Vendor isolation & end-to-end tests
├── Dockerfile
├── .dockerignore
└── requirements.txt
```
## Setup & Run Locally
1. **Clone the repo and create a virtual environment:**
   ```bash
   git clone https://github.com/pranavcpatil05/supply-chain-sla-rag.git
   cd supply-chain-sla-rag
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
   *(On Linux/macOS/WSL, use `source venv/bin/activate` instead of `venv\Scripts\activate`.)*

2. **Add your `.env` file (no spaces around `=`):**
   ```env
   GROQ_API_KEY=your_groq_api_key_here
   ```

3. **Seed SQLite and build search indexes:**
   ```bash
   python scripts/seed_db.py
   python -m app.services.ingestion
   ```

4. **Start the FastAPI server:**
   ```bash
   uvicorn app.main:app --reload
   ```
   Open `[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)` to test endpoints in Swagger UI.

## Run with Docker
The `Dockerfile` uses `python:3.12-slim` and installs CPU-only PyTorch to keep the image lean and fast to build.
```bash
docker build -t supply-chain-sla-rag .
docker run --rm -p 8000:8000 --env-file .env supply-chain-sla-rag
```
Open `[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)` to verify `GET /health` and `POST /evaluate`.

## API Endpoints
- `GET /health` — Checks if SQLite DB, Qdrant store, and BM25 index are ready.
- `POST /ingest` — Re-reads PDFs in `data/slas/` and rebuilds Qdrant and BM25 indexes.
- `POST /evaluate` — Runs the full pipeline and returns a validated `SLADecision` JSON.

### Example Request (`POST /evaluate`)
```json
{
  "query": "Bharat Express delayed Order #4092 by 4 days. Can we claim a penalty or cancel?"
}
```

### Example Response
```json
{
  "order_id": 4092,
  "vendor_name": "Bharat Express Logistics",
  "order_value": 450000.0,
  "delay_days": 4,
  "penalty_eligible": true,
  "estimated_penalty_amount": 18000.0,
  "cancellation_eligible": true,
  "clause_citations": [
    "bharat_express_sla.pdf Page 2, Clause 4.1",
    "bharat_express_sla.pdf Page 2, Clause 4.2",
    "bharat_express_sla.pdf Page 2, Clause 6.1"
  ],
  "reasoning": "The SLA grants a 2-day grace period (Clause 4.1). With a 4-day delay, 2 days are billable at 2% per day (INR 18,000), under the 10% cap (Clause 4.2). Cancellation is allowed due to 3 breaches in the quarter (Clause 6.1).",
  "confidence": "HIGH"
}
```

## Testing & Evaluation
Run the verification script:
```bash
python -m tests.test_pipeline
```
- **Vendor Isolation Test:** 0% cross-vendor leakage across all 3 vendors.
- **End-to-End Decision Test:** 3/3 business logic cases passing (penalty within cap, inside grace period, and cancellation trigger).

## Roadmap
- **`main` (v1 — Complete):** Deterministic Hybrid RAG + SQL decision engine, FastAPI server, and Docker container.
- **`agentic-v2` (Planned):** Autonomous tool-calling agent (`get_order_details`, `search_sla_clauses`, `calculate_penalty`) with multi-order comparison, human-approval escalation flags, and execution trace logging.