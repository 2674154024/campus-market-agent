from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from campus_market_backend.schemas.agent import AgentTrace
from campus_market_backend.schemas.demand import DemandOut
from campus_market_backend.schemas.item import ItemOut


class MatchBreakdown(BaseModel):
    semantic: float = Field(ge=0, le=1)
    price: float = Field(ge=0, le=1)
    condition: float = Field(ge=0, le=1)
    attributes: float = Field(ge=0, le=1)
    location: float = Field(ge=0, le=1)
    time: float = Field(ge=0, le=1)
    freshness: float = Field(ge=0, le=1)


class MatchMeta(BaseModel):
    total_candidates: int = Field(ge=0)
    recall_count: int = Field(ge=0)
    ranking_mode: Literal["rule", "llm"] = "rule"
    embedding_provider: str
    vector_engine: str
    warnings: list[str] = Field(default_factory=list)
    generated_at: datetime
    excluded_self_count: int = Field(default=0, ge=0)
    agent_trace: AgentTrace | None = None


class MatchedItem(BaseModel):
    rank: int = Field(ge=1)
    score: float = Field(ge=0, le=100)
    rule_score: float = Field(ge=0, le=100)
    semantic_score: float = Field(ge=0, le=1)
    breakdown: MatchBreakdown
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    item: ItemOut


class DemandMatchResult(MatchMeta):
    demand: DemandOut
    matches: list[MatchedItem] = Field(default_factory=list)


class MatchedDemand(BaseModel):
    rank: int = Field(ge=1)
    score: float = Field(ge=0, le=100)
    rule_score: float = Field(ge=0, le=100)
    semantic_score: float = Field(ge=0, le=1)
    breakdown: MatchBreakdown
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    demand: DemandOut


class ItemMatchResult(MatchMeta):
    item: ItemOut
    matches: list[MatchedDemand] = Field(default_factory=list)
