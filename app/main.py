import os
from fastapi import FastAPI, HTTPException

from app.core.config import BM25_INDEX_PATH, DB_PATH, QDRANT_PATH
from app.db.database import get_order_with_vendor, list_vendor_names
from app.schemas.sla import EvaluateRequest, SLADecision
from app.services.ingestion import build_indexes
from app.services.llm_engine import extract_entities, generate_sla_decision
from app.services.retrieval import retrieve_sla_clauses

app = FastAPI(
    title = "Supply-Chain SLA & Vendor Risk Decision Engine",
    description="Hybrid RAG + SQL engine for vendor delay penalty and cancellation decision.",
    version = "1.0.0",
    )

@app.get("/health")
def health_check():
    """Verify that SQLite DB, Qdrant store, and BM25 index are present."""
    return {
        "status": "ok",
        "sqlite_ready": os.path.exists(DB_PATH),
        "qdrant": os.path.exists(QDRANT_PATH),
        "bm25_ready": os.path.exists(BM25_INDEX_PATH),
    }

@app.post("/ingest")
def ingest_pdf():
    """Re-extract all SLA PDFs in data/sla and rebuild Qdrant + BM25 indexes"""
    try:
        total_chunks = build_indexes()
        return {"status":"indexed", "total_chunks": total_chunks}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/evaluate", response_model=SLADecision)
def evaluate_sla(request: EvaluateRequest):
    """Run Entity Extraction -> SQL lookup -> Hybrid RAG + Reranker -> LLM Decision."""
    known_vendors = list_vendor_names()
    entities = extract_entities(request.query, known_vendors)

    if entities.order_id is None:
        raise HTTPException(
            status_code= 500,
            detail = "Please include a valid order ID in your question (e.g., Order #4092)",
        )

    order_record = get_order_with_vendor(entities.order_id)
    if order_record is None:
        raise HTTPException(
            stauts_code = 404,
            detail = f"Order #{entities.order_id} was not found in the database."
            )

    clauses = retrieve_sla_clauses(
        query= request.query,
        vendor_name=order_record["vendor_name"],
        top_k=3,
    )
    if not clauses:
        raise HTTPException(
            status_code = 404,
            detail= f"No SLA clauses found for vendor '{order_record['vendor_name']}'. Run Post /ingest first."
        )
    decision = generate_sla_decision(request.query, order_record, clauses)
    return decision