"""六个校园交易智能体的目录与轨迹构造工具。

智能体业务逻辑分别落在 demand_parser、item_parser、matching_service、
pricing_service、communication_service 与 risk_service 中；本模块只负责
把它们的真实执行过程整理成前端可展示的统一目录和轨迹，不虚构不存在的步骤。
"""

from __future__ import annotations

from datetime import UTC, datetime

from campus_market_backend.schemas.agent import AgentInfo, AgentTrace, AgentTraceStep

AGENTS: tuple[AgentInfo, ...] = (
    AgentInfo(
        id="demand_understanding",
        name="需求理解 Agent",
        stage="理解需求",
        role="把自然语言求购描述转成结构化需求，主动发现缺失字段",
        description="识别品类、品牌、规格、成色、预算、数量、地点和时间，生成追问与置信度。",
        tools=["大模型结构化抽取", "品类词典", "JSON Schema 校验", "规则降级"],
        capabilities=["字段抽取", "缺失追问", "置信度评估"],
        route="/demands/new",
        icon="ChatLineRound",
    ),
    AgentInfo(
        id="item_parsing",
        name="商品解析 Agent",
        stage="理解商品",
        role="从卖家描述中抽取出售信息，减少重复填写",
        description="识别标题、分类、售价、原价、成色、规格、品牌、交易地点和标签。",
        tools=["大模型结构化抽取", "规则解析", "JSON Schema 校验"],
        capabilities=["标题生成", "价格/成色识别", "分类与标签"],
        route="/items/new",
        icon="Goods",
    ),
    AgentInfo(
        id="supply_demand_matching",
        name="供需匹配 Agent",
        stage="双向匹配",
        role="把求购需求和在售商品互相推荐，并解释匹配理由",
        description="先按分类、状态和预算做条件过滤，再结合语义召回、规则打分和大模型重排。",
        tools=["ChromaDB 向量检索", "BGE/哈希 Embedding", "规则评分", "大模型重排"],
        capabilities=["条件过滤", "语义召回", "综合评分", "匹配理由"],
        route="/matches",
        icon="Connection",
    ),
    AgentInfo(
        id="price_assessment",
        name="价格评估 Agent",
        stage="价格参考",
        role="基于同分类在售样本给出参考区间和影响因素",
        description="按成色和使用时长校正价格，结合样本统计与大模型解释给出依据。",
        tools=["同类在售样本", "分位数统计", "成色/时长校正", "大模型解释"],
        capabilities=["参考区间", "中位价", "影响因素", "置信度"],
        route="/assistant?mode=price",
        icon="Money",
    ),
    AgentInfo(
        id="communication_assistant",
        name="沟通辅助 Agent",
        stage="沟通表达",
        role="根据角色和场景生成议价、约见、追问话术",
        description="检索校园交易知识库，输出友好、简洁、坚定三种语气版本和安全提醒。",
        tools=["知识库检索", "场景识别", "大模型改写", "安全检查"],
        capabilities=["话术生成", "场景适配", "安全提醒"],
        route="/assistant?mode=communication",
        icon="ChatDotRound",
    ),
    AgentInfo(
        id="risk_review",
        name="风险审核 Agent",
        stage="风险审核",
        role="识别异常低价、站外引导、预付定金等风险",
        description="规则引擎先拦截高风险话术，再由大模型补充解释；高风险记录交管理员复核。",
        tools=["规则引擎", "大模型复核", "人工复核队列"],
        capabilities=["风险分级", "风险点解释", "处置建议", "人工复核"],
        route="/assistant?mode=risk",
        icon="Warning",
    ),
)

AGENT_MAP = {agent.id: agent for agent in AGENTS}


def list_agents() -> list[AgentInfo]:
    return list(AGENTS)


def trace_step(
    agent_id: str,
    action: str,
    detail: str,
    *,
    status: str = "completed",
    provider: str | None = None,
) -> AgentTraceStep:
    agent = AGENT_MAP.get(agent_id)
    return AgentTraceStep(
        agent_id=agent_id,
        agent_name=agent.name if agent else agent_id,
        action=action,
        detail=detail,
        status=status,  # type: ignore[arg-type]
        provider=provider,
    )


def build_trace(
    workflow: str,
    summary: str,
    steps: list[AgentTraceStep],
) -> AgentTrace:
    return AgentTrace(
        workflow=workflow,
        summary=summary,
        steps=steps,
        generated_at=datetime.now(UTC),
    )
