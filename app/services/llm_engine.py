import json
from openai import OpenAI

from app.core.config import GROQ_API_KEY, GROQ_BASE_URL, LLM_MODEL
from app.schemas.sla import QueryEntities, SLADecision

_client = None

def _get_client() -> OpenAI:
    global _client
    if _client is None:
        if not GROQ_API_KEY or GROQ_API_KEY == "your_groq_api_key_here":
            raise ValueError("GROQ_API_KEY is missing or still set to placeholder in .env")
        _client = OpenAI(api_key= GROQ_API_KEY, base_url = GROQ_BASE_URL)
    return _client

def extract_entities(query: str, known_vendors: list[str]) -> QueryEntities:
    """Step A: Extract order_id and match partial vendor name to official SQLite vendor list."""
    client = _get_client()

    system_prompt = (
        "You extracted structured entities from supply-chain questions. "
        "Return ONLY a valid JSON object with keys 'order_id' (integer or null)"
        "and 'vendor_name' (exact match from provided vendor list or null)."
        "Do not add explanations or markdown"
    )

    user_prompt = (
        f"Official vendor names: {json.dumps(known_vendors)}\n"
        f"User question: {query}"
    )

    response = client.chat.completions.create(
    model=LLM_MODEL,
    temperature=0,
    response_format={"type": "json_object"},
    messages=[
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ],
)
    raw_json = response.choices[0].message.content
    return QueryEntities.model_validate_json(raw_json)

def generate_sla_decision(
        query: str, order_record: dict, clauses: list[dict]
) -> SLADecision:
    """Step B: produce a grounded, pydantic-validated SLADecision from SQL facts + Top 3 clauses."""
    client = _get_client()

    formatted_clauses = "\n\n".join(
        f"[{c['doc_name']}, page {c['page']}]\n{c['text']}"
        for c in clauses
    )

    system_prompt = (
        "You are a supply-chain SLA compliance analyst. Return ONLY a valid JSON object"
        "matching this exact schema:\n"
        "{\n"
        ' "order_id": int,\n'
        '  "vendor_name": str,\n'
        '  "order_value": float,\n'
        '  "delay_days": int,\n'
        '  "penalty_eligible": bool,\n'
        '  "estimated_penalty_amount": float,\n'
        '  "cancellation_eligible": bool,\n'
        '  "clause_citations": [str],\n'
        '  "reasoning": str,\n'
        '  "confidence": "HIGH" | "MEDIUM" | "LOW"\n'
        "}\n\n"
        "STRICT RULES: \n"
        "1. Use ONLY the provided SQL record and SLA clauses. Never invent rates, caps, or grace periods.\n"
        "2. Compute billable_days = max(0, delay_days - grace_period). Multiply billable_days by the daily "
        "penalty % and enforce the maximum cap % on order_value.\n"
        "3. Populate clause_citations with exact strings like 'bharat_express_sla.pdf Page 2, Clause 4.2'.\n"
        "4. If the clauses do not contain a penalty rule, set penalty_eligible=false, "
        "estimated_penalty_amount=0.0, and confidence='LOW'."
    )

    user_prompt = (
        f"User question: {query}\n\n"
        f"SQL Order Record (INR): \n{json.dumps(order_record, indent=2)}\n\n"
        f"Retrieved Top 3 SLA Clauses: \n{formatted_clauses}"
    )

    response = client.chat.completions.create(
        model = LLM_MODEL,
        temperature = 0,
        response_format = {"type": "json_object"},
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
    ],
    )

    raw_json = response.choices[0].message.content
    return SLADecision.model_validate_json(raw_json)