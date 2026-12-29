import os
import pickle
import re
from pypdf import PdfReader
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from app.core.config import (BM25_INDEX_PATH, CHUNK_OVERLAP, CHUNK_SIZE, QDRANT_PATH,)

SLA_DIR = os.path.join("data","slas")
COLLECTION_NAME = "sla_clauses"
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

VENDOR_FILE_MAP = {
    "bharat_express_sla.pdf": "Bharat Express Logistics",
    "deccan_freight_sla.pdf": "Deccan Freight Carriers",
    "sahyadri_packaging_sla.pdf": "Sahyadri Packaging Pvt. Ltd.",
}

def clean_text(text: str) -> str:
    """collapse extra whitespace or newlines while keeping clause numbers intact."""
    return re.sub(r"\s+"," ",text).strip()


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """split text into overlapping characters windows."""
    if not text:
        return []
    chunks = []
    start = 0
    step = max(1, chunk_size - overlap)
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start += step
    return chunks

def extract_chunks_from_pdfs() -> list[dict]:
    """Read all SLA PDFs in data/slas and return metadata-tagged chunks."""
    all_chunks = []
    chunk_id = 0

    for filename, vendor_name in VENDOR_FILE_MAP.items():
        filepath = os.path.join(SLA_DIR, filename)
        if not os.path.exists(filepath):
            print(f"Warning: Missing PDF skipped -> {filepath}")
            continue
        reader = PdfReader(filepath)
        for page_num, page in enumerate(reader.pages, start=1):
            raw_text = page.extract_text() or ""
            cleaned = clean_text(raw_text)
            for piece in chunk_text(cleaned):
                all_chunks.append(
                    {
                        "chunk_id": chunk_id,
                        "vendor": vendor_name,
                        "doc_name": filename,
                        "page": page_num,
                        "text": piece
                    }
                )
                chunk_id +=1

    return all_chunks

def build_indexes() -> int:
    """Extract PDF's build local Qdrant vector index and BM25 keyword index."""
    chunks = extract_chunks_from_pdfs()
    if not chunks:
        raise ValueError("No Chunks extracted. Check that PDFs exist inside data/slas.")

    print(f"loading embedding model ({EMBEDDING_MODEL_NAME})...")
    model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    texts = [c["text"] for c in chunks]
    vectors = model.encode(texts, show_progress_bar = False).tolist()
    os.makedirs(QDRANT_PATH, exist_ok=True)
    client = QdrantClient(path=QDRANT_PATH)
    vector_size = len(vectors[0]) 

    if client.collection_exists(COLLECTION_NAME):
        client.delete_collection(COLLECTION_NAME)

    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
    )

    points = [
        PointStruct(id=c["chunk_id"], vector = vec, payload=c)
        for c, vec in zip(chunks, vectors)
    ]
    client.upsert(collection_name=COLLECTION_NAME, points= points)
    client.close()

    tokenized_corpus = [c["text"].lower().split() for c in chunks]
    bm25 = BM25Okapi(tokenized_corpus)

    os.makedirs(os.path.dirname(BM25_INDEX_PATH), exist_ok=True)
    with open(BM25_INDEX_PATH, "wb") as f:
        pickle.dump({"bm25": bm25, "chunks": chunks}, f)

    print(f"Indexed {len(chunks)} chunks into Qdrant ({QDRANT_PATH}) and BM25 ({BM25_INDEX_PATH}).")
    return len(chunks)

if __name__ == "__main__":
    build_indexes()