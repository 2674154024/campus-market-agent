"""智能体目录与运行轨迹的数据结构。"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AgentInfo(BaseModel):
    id: str
    name: str
    stage: str
    role: str
    description: str
    tools: list[str] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)
    route: str | None = None
    icon: str = "MagicStick"


class AgentTraceStep(BaseModel):
    agent_id: str
    agent_name: str
    action: str
    detail: str
    status: Literal["completed", "fallback", "skipped"] = "completed"
    provider: str | None = None


class AgentTrace(BaseModel):
    workflow: str
    summary: str
    steps: list[AgentTraceStep] = Field(default_factory=list)
    generated_at: datetime | None = None
