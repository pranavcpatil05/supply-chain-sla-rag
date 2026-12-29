import pickle
from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchValue
from sentence_transformers import CrossEncoder, SentenceTransformer

from app.core.config import BM25_INDEX_PATH, QDRANT_PATH
from app.services.ingestion import COLLECTION_NAME, EMBEDDING_MODEL_NAME

RERANKER_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"
RRF_K = 60

_embed_model = None
_reranker_model = None
_bm25_data = None

def _get_embed_model() -> SentenceTransformer:
    global _embed_model
    if _embed_model is None:
        _embed_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    return _embed_model

def _get_reranker() -> CrossEncoder:
    global _reranker_model
    if _reranker_model is None:
        _reranker_model = CrossEncoder(RERANKER_MODEL_NAME)
    return _reranker_model

def _get_bm25_data() -> dict:
    global _bm25_data
    if _bm25_data is None:
        with open(BM25_INDEX_PATH, "rb") as f:
            _bm25_data = pickle.load(f)
    return _bm25_data

def _dense_search(query: str, vendor_name: str, limit: int = 10) -> list[dict]:
    """Search Qdrant vector filtered strictly by vendor_name"""
    model = _get_embed_model()
    query_vector = model.encode(query).tolist()

    client = QdrantClient(path=QDRANT_PATH)
    vendor_filter = Filter(
        must=[FieldCondition(key="vendor", match=MatchValue(value=vendor_name))]
    )

    response = client.query_points(
        collection_name=COLLECTION_NAME,
        query = query_vector,
        query_filter = vendor_filter,
        limit= limit,
    )
    client.close()

    return [point.payload for point in response.points]

def _bm25_search(query: str, vendor_name: str, limit: int = 10) -> list[dict]:
    """search BM25 keyword index filtered strictly by vendor_name"""
    data = _get_bm25_data()
    bm25 = data["bm25"]
    chunks = data["chunks"]

    query_tokens = query.lower().split()
    scores = bm25.get_scores(query_tokens)

    vendor_scored = [
        (score, chunk)
        for score, chunk in zip(scores, chunks)
        if chunk["vendor"] == vendor_name
    ]
    vendor_scored.sort(key=lambda x: x[0], reverse = True)
    return [chunk for _, chunk in vendor_scored[:limit]]

def _reciprocal_rank_fusion(dense_results: list[dict], bm25_results: list[dict], k: int = RRF_K, limit: int = 10) -> list[dict]:
    """Merge dense and BM25 ranked lists using Reciprocal Rank Fusion."""
    rrf_scores: dict[int, float] = {}
    chunk_lookup: dict[int, dict] = {}

    for rank, chunk in enumerate(dense_results, start=1):
        cid = chunk["chunk_id"]
        rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (k + rank)
        chunk_lookup[cid] = chunk

    for rank, chunk in enumerate(bm25_results, start=1):
        cid = chunk["chunk_id"]
        rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (k + rank)
        chunk_lookup[cid] = chunk

    ranked_ids = sorted(rrf_scores.keys(), key=lambda cid: rrf_scores[cid], reverse=True)
    return [chunk_lookup[cid] for cid in ranked_ids[:limit]]

def retrieve_sla_clauses(query: str, vendor_name: str, top_k: int = 3) -> list[dict]:
    """Run vendor-filtered hybrid search (Qdrant + BM25), RRF, and cross-encoder reranking."""
    dense_hits = _dense_search(query, vendor_name, limit = 10)
    bm25_hits = _bm25_search(query, vendor_name, limit=10)
    candidates = _reciprocal_rank_fusion(dense_hits, bm25_hits, k = RRF_K, limit = 10)
    if not candidates:
        return []

    reranker = _get_reranker()
    pairs = [(query, c["text"]) for c in candidates]
    scores = reranker.predict(pairs)

    reranked = sorted(zip(scores, candidates), key = lambda x: x[0], reverse = True)
    results = []
    for score, chunk in reranked[:top_k]:
        item = dict(chunk)
        item["rerank_score"] = round(float(score), 4)
        results.append(item)
    return results
    
    