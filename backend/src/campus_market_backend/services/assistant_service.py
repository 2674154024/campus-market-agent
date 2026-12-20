"""交易助手聚合服务：状态、操作引导与一键交易简报。"""

from __future__ import annotations

from sqlalchemy.orm import Session

from campus_market_backend.models import User
from campus_market_backend.schemas.assistant import (
    AssistantStatus,
    BriefRequest,
    BriefResult,
    CommunicationRequest,
    GuideResult,
    GuideStep,
    LLMProviderStatus,
    PriceRequest,
    RiskReviewRequest,
    ViewerRole,
)
from campus_market_backend.services import (
    agent_registry,
    communication_service,
    knowledge_base,
    llm_provider,
    pricing_service,
    risk_service,
)
from campus_market_backend.services.assistant_common import load_assistant_context

_BUYER_GUIDE = GuideResult(
    title="买家交易指南",
    intro="从确认需求到完成交易，按步骤核对关键信息，遇到异常先暂停。",
    steps=[
        GuideStep(
            step=1,
            title="明确需求与预算",
            description="在发布需求时写清品类、成色、预算区间、交易地点和可交易时间。",
            tips=["需求越具体，越容易获得有效匹配"],
        ),
        GuideStep(
            step=2,
            title="核对商品与卖家",
            description="查看商品图片、描述、卖家信用信息和历史评价，必要时使用智能匹配辅助筛选。",
            tips=["不要只看价格，成色和配件同样重要"],
        ),
        GuideStep(
            step=3,
            title="平台内沟通",
            description="先在平台内确认成色、配件、价格和交易时间，保留沟通记录。",
            tips=["不要提供验证码、密码或身份证号"],
        ),
        GuideStep(
            step=4,
            title="当面验货再交接",
            description="优先选择校内公共场所，现场检查外观、功能和配件后再完成交接。",
            tips=["不提前转账、不付定金或押金", "对异常低价保持警惕"],
        ),
        GuideStep(
            step=5,
            title="完成评价与留痕",
            description="交易结束后如实评价；遇到纠纷可提交举报并保留证据。",
            tips=["保存聊天记录和商品页面截图"],
        ),
    ],
    safety_tips=[
        "优先在校内公共场所当面验货，不提前转账、不支付定金或押金。",
        "不向他人提供验证码、密码、身份证号或银行卡信息。",
        "遇到催促、异常低价或站外交易引导时，先暂停并联系管理员。",
    ],
)

_SELLER_GUIDE = GuideResult(
    title="卖家交易指南",
    intro="把商品信息写全、如实描述成色，按要求完成沟通和交接。",
    steps=[
        GuideStep(
            step=1,
            title="如实发布商品",
            description="上传清晰图片，填写品牌、规格、成色、价格、交易地点和可用时间。",
            tips=["瑕疵和配件缺失要提前说明"],
        ),
        GuideStep(
            step=2,
            title="合理定价",
            description="参考同分类在售价格和同类商品成色，设定可接受的议价空间。",
            tips=["可以使用价格参考助手查看同类样本"],
        ),
        GuideStep(
            step=3,
            title="筛选真实买家",
            description="优先响应需求明确的买家，在平台内确认价格和交易安排。",
            tips=["警惕要求站外交易或先付保证金的买家"],
        ),
        GuideStep(
            step=4,
            title="当面交接",
            description="约定公共场所和时间，当面展示商品并确认对方检查无误。",
            tips=["不扫描陌生二维码或点击不明链接"],
        ),
        GuideStep(
            step=5,
            title="完成订单与评价",
            description="交接后更新商品状态，按要求处理评价和售后沟通。",
            tips=["保留交易沟通记录"],
        ),
    ],
    safety_tips=[
        "不提前发货、不接受站外转账或异常付款码。",
        "不向他人提供验证码、密码、身份证号或银行卡信息。",
        "遇到催促、威胁或可疑身份时及时使用风险审核并联系管理员。",
    ],
)


def get_assistant_status(db: Session | None = None) -> AssistantStatus:
    """返回当前大模型、向量与知识库状态，不包含密钥。"""
    info = knowledge_base.index_info(db)
    status = llm_provider.status()
    providers = llm_provider.all_statuses()
    return AssistantStatus(
        llm=LLMProviderStatus.model_validate(status),
        providers={
            name: LLMProviderStatus.model_validate(value)
            for name, value in providers.items()
        },
        embedding_provider=str(info["provider"]),
        vector_engine=str(info["engine"]),
        knowledge_chunks=int(info["chunks"]),
        agents=agent_registry.list_agents(),
    )


def build_guide(role: ViewerRole = ViewerRole.buyer) -> GuideResult:
    """返回买家或卖家的交易操作引导。"""
    return _BUYER_GUIDE if role == ViewerRole.buyer else _SELLER_GUIDE


def build_brief(
    db: Session,
    actor: User,
    request: BriefRequest,
) -> BriefResult:
    """一次生成价格、沟通和风险三项交易辅助结果。"""
    context = load_assistant_context(
        db,
        actor,
        item_id=request.item_id,
        demand_id=request.demand_id,
        required=True,
    )
    if context is None:
        raise RuntimeError("交易标的上下文加载失败")

    price = pricing_service.evaluate_price(
        db,
        actor,
        PriceRequest(
            item_id=request.item_id,
            demand_id=request.demand_id,
            usage_months=request.usage_months,
        ),
        context=context,
    )
    communication = communication_service.generate_communication(
        db,
        actor,
        CommunicationRequest(
            item_id=request.item_id,
            demand_id=request.demand_id,
            scenario=request.scenario,
            context=request.context,
        ),
        context=context,
    )
    risk = risk_service.assess_risk(
        db,
        actor,
        RiskReviewRequest(
            item_id=request.item_id,
            demand_id=request.demand_id,
            text=request.context or "",
        ),
        persist=False,
        context=context,
    )

    if price.available:
        price_text = f"价格参考区间 {price.low:.0f}–{price.high:.0f} 元"
    else:
        price_text = "同类样本不足，暂无价格区间"
    summary = (
        f"{context.target_label}：{price_text}；"
        f"风险等级为{risk.risk_label}，已生成三条沟通话术。"
    )[:500]
    warnings: list[str] = []
    for result_warnings in (price.warnings, communication.warnings, risk.warnings):
        for warning in result_warnings:
            if warning not in warnings:
                warnings.append(warning)

    trace_steps = []
    for result in (price, communication, risk):
        if result.agent_trace is not None:
            trace_steps.extend(result.agent_trace.steps)
    brief_trace = agent_registry.build_trace(
        "交易简报多智能体协作",
        f"{context.target_label}：{summary[:200]}",
        trace_steps,
    )

    return BriefResult(
        target=context.target,
        viewer_role=communication.viewer_role,
        viewer_role_label=communication.viewer_role_label,
        summary=summary,
        price=price,
        communication=communication,
        risk=risk,
        warnings=warnings,
        agent_trace=brief_trace,
    )
