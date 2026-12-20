"""沟通辅助：议价/约见话术、检查清单与安全提醒。"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session

from campus_market_backend.models import User
from campus_market_backend.schemas.assistant import (
    CommunicationRequest,
    CommunicationResult,
    CommunicationScenario,
    CommunicationVariant,
    ViewerRole,
)
from campus_market_backend.services import agent_registry, knowledge_base, llm_provider
from campus_market_backend.services.assistant_common import (
    AssistantContext,
    format_budget,
    load_assistant_context,
    request_llm_json,
    target_price_hint,
)

logger = logging.getLogger(__name__)

_SCENARIO_LABELS: dict[CommunicationScenario, str] = {
    CommunicationScenario.inquiry: "初次询问",
    CommunicationScenario.bargain: "议价沟通",
    CommunicationScenario.meetup: "约见验货",
    CommunicationScenario.followup: "跟进回复",
}
_TONE_LABELS = {"friendly": "友好", "concise": "简洁", "firm": "坚定"}
_TONES = ("friendly", "concise", "firm")

_SAFETY_TIPS = [
    "不提前转账、不付定金或押金，优先当面验货后交接。",
    "不轻信明显低于市场价的商品，不扫陌生二维码。",
    "尽量在校内公共场所交易，保留聊天记录和商品信息。",
]

_BASE_CHECKLIST = [
    "确认商品成色、配件、瑕疵和保修情况。",
    "核对价格、数量、交付方式和交易时间。",
    "提前约好校内公共场所，当面验货后再交接。",
    "保留聊天记录和商品页面，遇到异常及时举报。",
]

_COMMUNICATION_SYSTEM_PROMPT = """你是校园二手交易的沟通辅助助手。
根据给定的商品/求购信息、用户角色和沟通场景，生成三条可直接修改后使用的沟通话术。
只输出 JSON 对象，不要输出 Markdown 代码块，字段：
- variants: 长度必须为 3 的数组，每项包含 tone（依次为 friendly、concise、firm）和 content；
- checklist: 3-5 条沟通前检查事项；
- safety_tips: 2-4 条安全提醒。
不得建议提前转账、支付定金、扫陌生二维码或脱离校内公共场所验货；
涉及线下交易时必须提醒当面验货。不要编造商品没有的成色或配件信息。"""


def _location_phrase(context: AssistantContext) -> str:
    parts = []
    if context.target.location:
        parts.append(f"地点在{context.target.location}")
    if context.target.available_time:
        parts.append(f"时间上{context.target.available_time}")
    return "，".join(parts)


def _core_message(context: AssistantContext, scenario: CommunicationScenario) -> str:
    target = context.target_label
    price_hint = target_price_hint(context)
    location = _location_phrase(context)
    is_buyer = context.viewer_role == ViewerRole.buyer

    if scenario == CommunicationScenario.inquiry:
        if is_buyer:
            return (
                f"我对{target}比较感兴趣，想确认一下目前是否还能交易，"
                "以及成色、配件和可交易时间。"
            )
        return (
            f"关于{target}，我可以补充说明成色、配件和可交易时间，"
            "欢迎进一步沟通。"
        )

    if scenario == CommunicationScenario.bargain:
        if is_buyer:
            return (
                f"我对{target}比较感兴趣，想和你商量一下价格。{price_hint}，"
                "如果有空间的话希望能再优惠一点。"
            )
        return (
            f"关于{target}的价格，我们可以再商量。{price_hint}，"
            "你有具体预期的话可以直接告诉我。"
        )

    if scenario == CommunicationScenario.meetup:
        location_text = f"{location}。" if location else ""
        return (
            f"如果{target}合适，我们可以约个时间当面验货，"
            f"确认无误后再交易。{location_text}"
        )

    if is_buyer:
        return f"同学你好，想跟进一下{target}的情况，方便的时候请回复一下。"
    return f"同学你好，关于{target}，如果还有需要可以继续联系，方便时请回复。"


def _wrap_tone(content: str, tone: str) -> str:
    if tone == "friendly":
        return f"同学你好！{content} 麻烦你啦，谢谢～"
    if tone == "firm":
        return f"同学你好，{content} 请明确回复是否可行，谢谢。"
    return content


def _rule_variants(context: AssistantContext, scenario: CommunicationScenario) -> list[CommunicationVariant]:
    core = _core_message(context, scenario)
    return [
        CommunicationVariant(tone=tone, tone_label=_TONE_LABELS[tone], content=_wrap_tone(core, tone))
        for tone in _TONES
    ]


def _rule_checklist(scenario: CommunicationScenario) -> list[str]:
    checklist = list(_BASE_CHECKLIST)
    if scenario == CommunicationScenario.meetup:
        checklist.insert(2, "提前确认时间和地点，避免临时变更。")
    if scenario == CommunicationScenario.bargain:
        checklist.insert(1, "先确认成色与配件，再讨论价格。")
    if scenario == CommunicationScenario.followup:
        checklist.append("对方未回复时礼貌跟进，不频繁催促。")
    return checklist


def _format_context(context: AssistantContext) -> str:
    target = context.target
    lines = [
        f"标的：{context.target_label}",
        f"类别：{target.category_name or '未填写'}",
        f"成色：{target.condition.value if target.condition else '未指定'}",
        f"价格/预算：{target_price_hint(context)}",
        f"地点：{target.location or '未填写'}",
        f"可交易时间：{target.available_time or '未填写'}",
        f"当前用户角色：{context.role_label}",
    ]
    return "\n".join(lines)


def _knowledge_context(scenario: CommunicationScenario, db: Session) -> str:
    result = knowledge_base.search_knowledge(
        f"校园二手交易 {_SCENARIO_LABELS[scenario]} 沟通 安全",
        top_k=3,
        db=db,
    )
    if not result.matches:
        return "无额外知识库片段。"
    return "\n".join(
        f"- 《{match.chunk.document}·{match.chunk.section}》：{match.chunk.excerpt}"
        for match in result.matches
    )


def _apply_llm_variants(
    result: CommunicationResult,
    context: AssistantContext,
    db: Session,
) -> CommunicationResult:
    scenario_label = _SCENARIO_LABELS[result.scenario]
    user_prompt = (
        f"{_format_context(context)}\n"
        f"场景：{scenario_label}\n"
        f"用户补充：{context.description[:200]}\n"
        f"知识库参考：\n{_knowledge_context(result.scenario, db)}\n"
    )
    llm_result = request_llm_json(
        [
            {"role": "system", "content": _COMMUNICATION_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]
    )
    warnings = list(result.warnings)
    if llm_result.warning:
        warnings.append(llm_result.warning)
        return result.model_copy(update={"warnings": warnings})
    data = llm_result.data
    if not data:
        return result

    raw_variants = data.get("variants")
    parsed: dict[str, str] = {}
    if isinstance(raw_variants, list):
        for item in raw_variants:
            if not isinstance(item, dict):
                continue
            tone = str(item.get("tone", "")).strip()
            content = str(item.get("content", "")).strip()
            if tone in _TONES and content:
                parsed[tone] = content[:600]
    if set(parsed) != set(_TONES):
        warnings.append("大模型返回的话术不完整，已使用模板话术补齐。")
        return result.model_copy(update={"warnings": warnings})

    variants = [
        CommunicationVariant(tone=tone, tone_label=_TONE_LABELS[tone], content=parsed[tone])
        for tone in _TONES
    ]

    checklist = _rule_checklist(result.scenario)
    raw_checklist = data.get("checklist")
    if isinstance(raw_checklist, list):
        llm_checklist = [
            str(entry).strip()[:120]
            for entry in raw_checklist[:5]
            if str(entry).strip()
        ]
        if len(llm_checklist) >= 2:
            checklist = llm_checklist

    return result.model_copy(
        update={
            "variants": variants,
            "checklist": checklist,
            "warnings": warnings,
            "llm_used": True,
        }
    )


def _communication_trace(result: CommunicationResult):
    steps = [
        agent_registry.trace_step(
            "communication_assistant",
            "识别场景与角色",
            f"当前为用户身份“{result.viewer_role_label}”，场景为“{result.scenario_label}”。",
        ),
        agent_registry.trace_step(
            "communication_assistant",
            "检索知识库",
            (
                "围绕当前场景检索校园交易知识与安全提醒，作为话术改写参考。"
                if result.llm_used
                else "未调用大模型，未使用知识库改写。"
            ),
            status="completed" if result.llm_used else "skipped",
        ),
        agent_registry.trace_step(
            "communication_assistant",
            "生成三种语气版本",
            (
                f"由 {llm_provider.status().get('label', '大模型')} 改写为友好、简洁、坚定三版话术。"
                if result.llm_used
                else "使用角色与场景模板生成友好、简洁、坚定三版话术。"
            ),
            status="completed" if result.llm_used else "fallback",
            provider=str(llm_provider.status().get("label", "大模型")) if result.llm_used else None,
        ),
        agent_registry.trace_step(
            "communication_assistant",
            "安全核对",
            f"附加 {len(result.checklist)} 项检查清单和 {len(result.safety_tips)} 条安全提醒。",
        ),
    ]
    return agent_registry.build_trace(
        "沟通辅助 Agent 工作流",
        f"面向{result.viewer_role_label}的{result.scenario_label}话术：{result.variants[0].content[:160]}"
        if result.variants
        else f"面向{result.viewer_role_label}的{result.scenario_label}话术。",
        steps,
    )


def generate_communication(
    db: Session,
    actor: User,
    request: CommunicationRequest,
    *,
    context: AssistantContext | None = None,
) -> CommunicationResult:
    """生成三种语气的话术，并可回退到角色/场景模板。"""
    current_context = context or load_assistant_context(
        db,
        actor,
        item_id=request.item_id,
        demand_id=request.demand_id,
    )
    if current_context is None:
        raise ValueError("沟通辅助缺少商品或求购需求上下文")

    result = CommunicationResult(
        target=current_context.target,
        viewer_role=current_context.viewer_role,
        viewer_role_label=current_context.role_label,
        scenario=request.scenario,
        scenario_label=_SCENARIO_LABELS[request.scenario],
        variants=_rule_variants(current_context, request.scenario),
        checklist=_rule_checklist(request.scenario),
        safety_tips=list(_SAFETY_TIPS),
        warnings=[],
        llm_used=False,
    )
    result = _apply_llm_variants(result, current_context, db)
    return result.model_copy(update={"agent_trace": _communication_trace(result)})
