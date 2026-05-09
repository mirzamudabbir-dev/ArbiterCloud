"""Pydantic schemas for intent-aware routing (Feature 2)."""
from pydantic import BaseModel, Field


class IntentScore(BaseModel):
    value: float = Field(ge=0.0, le=1.0)
    signals: dict[str, float]
    method: str


class RoutingDecision(BaseModel):
    recommended_model_id: str
    tier: str
    score: IntentScore
    rationale: str
    alternatives: list[dict[str, object]]
