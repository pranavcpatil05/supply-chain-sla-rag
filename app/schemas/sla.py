from pydantic import BaseModel, Field

class EvaluateRequest(BaseModel):
    query: str = Field(
        ..., 
        examples = ["Bharat Express delayed Order #4092 by 4 days. Can we clain a penalty or cancel?"],)

class QueryEntities(BaseModel):
    order_id: int | None = None
    vendor_name: str | None = None

class SLADecision(BaseModel):
    order_id: int
    vendor_name: str
    order_value: float
    delay_days: int
    penalty_eligible: bool
    estimated_penalty_amount: float
    cancellation_eligible: bool
    clause_citations: list[str]
    reasoning: str
    confidence: str