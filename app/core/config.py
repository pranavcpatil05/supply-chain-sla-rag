import os
from dotenv import load_dotenv

# Loads variables from .env into os.environ
load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_BASE_URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-20b")

DB_PATH = os.getenv("DB_PATH", "data/supply_chain.db")
QDRANT_PATH = os.getenv("QDRANT_PATH", "qdrant_data")
BM25_INDEX_PATH = os.getenv("BM25_INDEX_PATH", "data/bm25_index.pkl")
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "80"))