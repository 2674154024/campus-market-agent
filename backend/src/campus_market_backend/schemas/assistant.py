"""M5 交易助手的数据结构。"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from campus_market_backend.schemas.agent import AgentInfo, AgentTrace
from campus_market_backend.schemas.common import Pagination
from campus_market_backend.schemas.item import ItemCondition
from campus_market_backend.schemas.user import UserBrief


class ViewerRole(str, Enum):
    buyer = "buyer"
    seller = "seller"


class CommunicationScenario(str, Enum):
    inquiry = "inquiry"
    bargain = "bargain"
    meetup = "meetup"
    followup = "followup"


class RiskLevel(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class RiskReviewStatus(str, Enum):
    pending = "pending"
    reviewed = "reviewed"


class AssistantTarget(BaseModel):
    """交易助手所针对的商品或求购需求摘要。"""

    kind: Literal["item", "demand"]
    id: int
    title: str
    category_name: str | None = None
    condition: ItemCondition | None = None
    price: float | None = None
    original_price: float | None = None
    budget_min: float | None = None
    budget_max: float | None = None
    location: str | None = None
    available_time: str | None = None


class LLMProviderStatus(BaseModel):
    provider: str
    label: str
    model: str
    base_url: str
    available: bool
    reason: str = ""


class AssistantStatus(BaseModel):
    llm: LLMProviderStatus
    providers: dict[str, LLMProviderStatus] = Field(default_factory=dict)
    embedding_provider: str
    vector_engine: str
    knowledge_chunks: int
    agents: list[AgentInfo] = Field(default_factory=list)


class SingleTargetRequest(BaseModel):
    item_id: int | None = Field(default=None, ge=1)
    demand_id: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def require_exactly_one_target(self) -> "SingleTargetRequest":
        if (self.item_id is None) == (self.demand_id is None):
            raise ValueError("请选择一个商品或求购需求，二者必须且只能指定一个")
        return self


class PriceRequest(SingleTargetRequest):
    usage_months: int | None = Field(default=None, ge=0, le=600)


class PriceFactor(BaseModel):
    label: str
    impact: Literal["up", "down", "neutral"] = "neutral"
    detail: str


class PriceComparable(BaseModel):
    id: int
    title: str
    price: float
    condition: ItemCondition
    condition_label: str
    location: str | None = None
    created_at: datetime


class PriceResult(BaseModel):
    target: AssistantTarget
    available: bool = True
    low: float
    mid: float
    high: float
    currency: str = "CNY"
    confidence: Literal["high", "medium", "low"] = "medium"
    confidence_label: str = "中"
    summary: str
    factors: list[PriceFactor] = Field(default_factory=list)
    comparables: list[PriceComparable] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    llm_used: bool = False
    disclaimer: str = "价格为基于同类在售信息的参考估算，不构成交易承诺。"
    agent_trace: AgentTrace | None = None


class CommunicationRequest(SingleTargetRequest):
    scenario: CommunicationScenario = CommunicationScenario.bargain
    context: str | None = Field(default=None, max_length=1000)


class CommunicationVariant(BaseModel):
    tone: Literal["friendly", "concise", "firm"]
    tone_label: str
    content: str


class CommunicationResult(BaseModel):
    target: AssistantTarget
    viewer_role: ViewerRole
    viewer_role_label: str
    scenario: CommunicationScenario
    scenario_label: str
    variants: list[CommunicationVariant]
    checklist: list[str] = Field(default_factory=list)
    safety_tips: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    llm_used: bool = False
    agent_trace: AgentTrace | None = None


class RiskReviewRequest(BaseModel):
    item_id: int | None = Field(default=None, ge=1)
    demand_id: int | None = Field(default=None, ge=1)
    text: str = Field(default="", max_length=4000)

    @model_validator(mode="after")
    def require_context(self) -> "RiskReviewRequest":
        if self.item_id is not None and self.demand_id is not None:
            raise ValueError("商品与求购需求只能指定一个")
        if not self.text.strip() and self.item_id is None and self.demand_id is None:
            raise ValueError("请填写消息或商品描述，或选择一个商品/求购需求")
        return self


class RiskPoint(BaseModel):
    code: str
    label: str
    level: RiskLevel
    detail: str
    advice: str


class RiskReviewResult(BaseModel):
    target: AssistantTarget | None = None
    risk_level: RiskLevel
    risk_label: str
    points: list[RiskPoint] = Field(default_factory=list)
    summary: str
    requires_admin_review: bool = False
    review_id: int | None = None
    warnings: list[str] = Field(default_factory=list)
    llm_used: bool = False
    agent_trace: AgentTrace | None = None


class RiskReviewAction(BaseModel):
    admin_note: str = Field(default="", max_length=500)


class RiskReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user: UserBrief
    item_id: int | None = None
    demand_id: int | None = None
    target_title: str | None = None
    text: str
    risk_level: RiskLevel
    risk_points: list[RiskPoint]
    summary: str
    status: RiskReviewStatus
    admin_note: str | None = None
    reviewer: UserBrief | None = None
    reviewed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class RiskReviewPage(BaseModel):
    items: list[RiskReviewOut]
    pagination: Pagination


class QARequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    item_id: int | None = Field(default=None, ge=1)
    demand_id: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def validate_optional_target(self) -> "QARequest":
        if self.item_id is not None and self.demand_id is not None:
            raise ValueError("商品与求购需求只能指定一个")
        return self


class QASource(BaseModel):
    document: str
    section: str
    chunk_id: int
    score: float
    excerpt: str


class QAResult(BaseModel):
    question: str
    answer: str
    sources: list[QASource] = Field(default_factory=list)
    mode: Literal["llm", "rule"] = "rule"
    warnings: list[str] = Field(default_factory=list)
    agent_trace: AgentTrace | None = None


class GuideStep(BaseModel):
    step: int
    title: str
    description: str
    tips: list[str] = Field(default_factory=list)


class GuideResult(BaseModel):
    title: str
    intro: str
    steps: list[GuideStep]
    safety_tips: list[str] = Field(default_factory=list)


class BriefRequest(SingleTargetRequest):
    scenario: CommunicationScenario = CommunicationScenario.inquiry
    usage_months: int | None = Field(default=None, ge=0, le=600)
    context: str | None = Field(default=None, max_length=1000)


class BriefResult(BaseModel):
    target: AssistantTarget
    viewer_role: ViewerRole
    viewer_role_label: str
    summary: str
    price: PriceResult
    communication: CommunicationResult
    risk: RiskReviewResult
    warnings: list[str] = Field(default_factory=list)
    agent_trace: AgentTrace | None = None
