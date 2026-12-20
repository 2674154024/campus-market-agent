"""交易安全风险审核：规则引擎 + 可选大模型 + 人工复核队列。"""

from __future__ import annotations

import logging
import re
import statistics
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from campus_market_backend.core.exceptions import AppError
from campus_market_backend.models import Item, RiskReview, User
from campus_market_backend.schemas.assistant import (
    RiskLevel,
    RiskPoint,
    RiskReviewAction,
    RiskReviewOut,
    RiskReviewPage,
    RiskReviewRequest,
    RiskReviewResult,
    RiskReviewStatus,
)
from campus_market_backend.schemas.common import build_pagination
from campus_market_backend.schemas.item import ItemStatus
from campus_market_backend.services import agent_registry, llm_provider
from campus_market_backend.services.assistant_common import (
    AssistantContext,
    load_assistant_context,
    request_llm_json,
)

logger = logging.getLogger(__name__)

_LEVEL_LABELS = {
    RiskLevel.low: "低风险",
    RiskLevel.medium: "中等风险",
    RiskLevel.high: "高风险",
}
_LEVEL_RANK = {RiskLevel.low: 0, RiskLevel.medium: 1, RiskLevel.high: 2}
_NEGATIONS = ("不", "别", "勿", "拒绝", "警惕", "谨防", "防止")


@dataclass(frozen=True)
class _RiskRule:
    code: str
    label: str
    level: RiskLevel
    pattern: re.Pattern[str]
    detail: str
    advice: str


def _rule(
    code: str,
    label: str,
    level: RiskLevel,
    pattern: str,
    detail: str,
    advice: str,
) -> _RiskRule:
    return _RiskRule(
        code=code,
        label=label,
        level=level,
        pattern=re.compile(pattern, flags=re.IGNORECASE),
        detail=detail,
        advice=advice,
    )


_RULES: tuple[_RiskRule, ...] = (
    _rule(
        "prohibited_goods",
        "疑似违禁或受限物品",
        RiskLevel.high,
        r"仿真枪|管制刀具|催泪器|窃听器|定位器|香烟|电子烟|白酒|烟酒|处方药|违禁药|迷药|安眠药|赌博|博彩|色情|代考|代写|论文包过|枪手|假证|假币|身份证|学生证|银行卡|手机卡|电话卡|卖号|租号",
        "内容中出现违禁品、证件、账号代考代写等敏感关键词。",
        "不要发布或交易违禁品；如已涉及请立即停止并联系管理员。",
    ),
    _rule(
        "advance_payment",
        "提前付款或资金欺诈",
        RiskLevel.high,
        r"先转|先付|预付|垫付|解冻|刷单|返现|代付|转定金|转押金|付定金|交定金|交押金|保证金|付款码|收款码|二维码|转账|转钱|汇款|套现|校园贷|网贷|借贷",
        "内容中出现提前转账、定金、押金、二维码或刷单返现等资金相关信号。",
        "不要提前转账、支付定金或押金，不扫陌生二维码；优先当面验货后交接。",
    ),
    _rule(
        "account_secret",
        "敏感信息泄露",
        RiskLevel.high,
        r"验证码|支付密码|银行卡号|密码|身份证号|短信验证|登录密码|账号密码",
        "内容中出现验证码、密码、身份证号等敏感信息相关描述。",
        "不要提供验证码、密码、身份证号或银行卡信息；不要点击陌生链接。",
    ),
    _rule(
        "off_platform_contact",
        "引导站外联系",
        RiskLevel.medium,
        r"加微信|加v|vx|weixin|加qq|扣扣|私聊|手机号|电话联系|站外|私下交易|(?:^|\D)1[3-9]\d{9}(?:\D|$)",
        "内容中出现微信、QQ、手机号或站外私聊引导，平台无法留存完整记录。",
        "尽量在平台内沟通并保留记录；确需联系方式时注意保护隐私，谨防站外诈骗。",
    ),
    _rule(
        "urgency_pressure",
        "催促成交",
        RiskLevel.medium,
        r"今天必须|马上转账|立即转账|过时不候|仅此一天|来不及了|截止今天|最后机会",
        "内容中出现限时、催促等施压表达，可能利用紧迫感促成交易。",
        "遇到催促时先暂停交易，核实商品和对方身份，确认无误后再决定。",
    ),
)

_RISK_SYSTEM_PROMPT = """你是校园二手交易风控助手。
请根据标的描述和用户消息，找出规则引擎可能遗漏的诈骗、违禁品、隐私泄露、诱导站外交易或催促成交信号。
只输出 JSON 对象，不要输出 Markdown 代码块，字段：
- risk_level: "low"、"medium" 或 "high"；
- summary: 不超过 120 字的中文说明；
- points: 数组，每项包含 code、label、level、detail、advice。
只报告文本中确实存在的风险，不要猜测，不要编造事实。"""


def _is_negated(source: str, start: int) -> bool:
    prefix = source[max(0, start - 4) : start]
    return any(negation in prefix for negation in _NEGATIONS)


def _find_hit(rule: _RiskRule, text: str) -> bool:
    for match in rule.pattern.finditer(text):
        if not _is_negated(text, match.start()):
            return True
    return False


def _rule_points(text: str) -> list[RiskPoint]:
    normalized = re.sub(r"\s+", "", (text or "").lower())
    points: list[RiskPoint] = []
    for rule in _RULES:
        if not _find_hit(rule, normalized):
            continue
        points.append(
            RiskPoint(
                code=rule.code,
                label=rule.label,
                level=rule.level,
                detail=rule.detail,
                advice=rule.advice,
            )
        )
    return points


def _abnormal_price_point(db: Session, context: AssistantContext | None) -> RiskPoint | None:
    if context is None or context.is_item is False:
        return None
    target = context.target
    query = select(Item).where(
        Item.category_id == context.category_id,
        Item.status == ItemStatus.active.value,
        Item.id != target.id,
    )
    prices = sorted(
        float(item.price)
        for item in db.scalars(query.limit(80)).all()
        if item.price is not None
    )
    if len(prices) < 3:
        return None
    median = statistics.median(prices)
    if median <= 0:
        return None
    item_price = target.price
    if item_price is None or item_price >= median * 0.5:
        return None
    return RiskPoint(
        code="abnormal_price",
        label="价格明显偏低",
        level=RiskLevel.medium,
        detail=f"挂牌价 {item_price:.2f} 元低于同分类在售中位价 {median:.2f} 元的 50%。",
        advice="低价可能伴随成色不符、配件缺失或诈骗风险，务必当面验货并核实来源。",
    )


def _stored_text(context: AssistantContext | None, raw_text: str) -> str:
    parts: list[str] = []
    if context is not None:
        parts.append(f"标的：{context.target_label}\n{context.description}")
    if raw_text.strip():
        parts.append(f"用户填写：{raw_text.strip()}")
    return "\n".join(parts).strip()[:4000]


def _combine_points(rule_points: list[RiskPoint], extra: list[RiskPoint]) -> list[RiskPoint]:
    seen_codes = {point.code for point in rule_points}
    seen_labels = {point.label for point in rule_points}
    combined = list(rule_points)
    for point in extra:
        if point.code in seen_codes or point.label in seen_labels:
            continue
        combined.append(point)
        seen_codes.add(point.code)
        seen_labels.add(point.label)
    combined.sort(
        key=lambda point: (-_LEVEL_RANK[point.level], point.code),
    )
    return combined[:10]


def _max_level(points: list[RiskPoint]) -> RiskLevel:
    if not points:
        return RiskLevel.low
    return max((point.level for point in points), key=lambda level: _LEVEL_RANK[level])


def _apply_llm_risk(
    db: Session,
    context: AssistantContext | None,
    stored_text: str,
    base_points: list[RiskPoint],
) -> tuple[list[RiskPoint], str, str, list[str], bool]:
    """返回 points、summary、risk_level 字符串、warnings、llm_used。"""
    rule_summary = (
        "检测到多项风险信号，请谨慎处理并优先选择当面验货。"
        if base_points
        else "未发现明显风险信号，仍需遵守当面验货、拒绝提前转账等基本安全规则。"
    )
    warnings: list[str] = []
    llm_result = request_llm_json(
        [
            {"role": "system", "content": _RISK_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"标的：{context.target_label if context else '未指定'}\n"
                    f"分类：{context.target.category_name if context and context.target.category_name else '未填写'}\n"
                    f"文本：\n{stored_text}\n"
                    f"规则引擎命中：{', '.join(point.label for point in base_points) or '无'}"
                ),
            },
        ]
    )
    if llm_result.warning:
        warnings.append(llm_result.warning)
        combined = _combine_points(base_points, [])
        return combined, rule_summary, _max_level(combined).value, warnings, False
    data = llm_result.data
    if not data:
        combined = _combine_points(base_points, [])
        return combined, rule_summary, _max_level(combined).value, warnings, False

    extra_points: list[RiskPoint] = []
    raw_points = data.get("points")
    if isinstance(raw_points, list):
        for raw_point in raw_points[:5]:
            if not isinstance(raw_point, dict):
                continue
            try:
                point = RiskPoint.model_validate(raw_point)
            except ValueError:
                continue
            point = point.model_copy(
                update={
                    "code": (f"llm_{point.code}"[:80] if point.code else ""),
                    "label": point.label[:80],
                    "detail": point.detail[:300],
                    "advice": point.advice[:300],
                }
            )
            if point.code:
                extra_points.append(point)

    combined = _combine_points(base_points, extra_points)
    summary_raw = data.get("summary")
    summary = (
        summary_raw.strip()[:500]
        if isinstance(summary_raw, str) and summary_raw.strip()
        else rule_summary
    )
    return combined, summary, _max_level(combined).value, warnings, True


def _risk_trace(
    result: RiskReviewResult,
    *,
    rule_hit_count: int,
    abnormal_price: bool,
    llm_used: bool,
):
    hit_labels = "、".join(point.label for point in result.points[:3])
    if rule_hit_count:
        rule_detail = f"规则扫描命中 {rule_hit_count} 项风险点"
        rule_detail += f"：{hit_labels}。" if hit_labels else "。"
    else:
        rule_detail = "规则扫描未发现明显风险点。"
    rule_detail += (
        " 异常价格校验发现风险。" if abnormal_price else " 异常价格校验未发现风险。"
    )
    steps = [
        agent_registry.trace_step("risk_review", "规则扫描", rule_detail),
        agent_registry.trace_step(
            "risk_review",
            "大模型复核",
            (
                f"由 {llm_provider.status().get('label', '大模型')} 对文本与规则命中项补充判断。"
                if llm_used
                else "未使用大模型复核，以规则判断为准。"
            ),
            status="completed" if llm_used else "fallback",
            provider=str(llm_provider.status().get("label", "大模型")) if llm_used else None,
        ),
        agent_registry.trace_step(
            "risk_review",
            "人工复核分流",
            (
                f"识别为高风险，已写入人工复核队列（编号 {result.review_id}）。"
                if result.requires_admin_review and result.review_id
                else (
                    "识别为高风险；当前为只读分析，未写入人工复核队列。"
                    if result.requires_admin_review
                    else "风险等级未达到高风险阈值，无需人工复核。"
                )
            ),
        ),
    ]
    return agent_registry.build_trace(
        "风险审核 Agent 工作流",
        result.summary[:240],
        steps,
    )


def assess_risk(
    db: Session,
    actor: User,
    request: RiskReviewRequest,
    *,
    persist: bool = True,
    context: AssistantContext | None = None,
) -> RiskReviewResult:
    """审核交易文本与商品/需求，高风险时写入人工复核队列。"""
    current_context = context
    if current_context is None:
        current_context = load_assistant_context(
            db,
            actor,
            item_id=request.item_id,
            demand_id=request.demand_id,
            required=False,
        )

    stored_text = _stored_text(current_context, request.text)
    if not stored_text:
        raise AppError(422, "VALIDATION_ERROR", "请填写消息或商品描述")

    rule_points = _rule_points(stored_text)
    abnormal = _abnormal_price_point(db, current_context)
    if abnormal is not None:
        rule_points.append(abnormal)

    points, summary, level_value, warnings, llm_used = _apply_llm_risk(
        db,
        current_context,
        stored_text,
        rule_points,
    )
    level = RiskLevel(level_value)
    requires_admin_review = level == RiskLevel.high
    review_id: int | None = None

    if persist and requires_admin_review:
        review = RiskReview(
            user_id=actor.id,
            item_id=request.item_id,
            demand_id=request.demand_id,
            target_title=current_context.target.title if current_context else None,
            text=stored_text,
            risk_level=level.value,
            risk_points=[point.model_dump(mode="json") for point in points],
            summary=summary,
            status=RiskReviewStatus.pending.value,
        )
        db.add(review)
        db.commit()
        db.refresh(review)
        review_id = review.id

    result = RiskReviewResult(
        target=current_context.target if current_context else None,
        risk_level=level,
        risk_label=_LEVEL_LABELS[level],
        points=points,
        summary=summary,
        requires_admin_review=requires_admin_review,
        review_id=review_id,
        warnings=warnings,
        llm_used=llm_used,
    )
    trace = _risk_trace(
        result,
        rule_hit_count=len(rule_points),
        abnormal_price=abnormal is not None,
        llm_used=llm_used,
    )
    return result.model_copy(update={"agent_trace": trace})


def _review_stmt():
    return select(RiskReview).options(
        selectinload(RiskReview.user),
        selectinload(RiskReview.reviewer),
    )


def list_risk_reviews(
    db: Session,
    *,
    status: RiskReviewStatus | None,
    page: int,
    page_size: int,
) -> RiskReviewPage:
    if page < 1:
        raise AppError(422, "VALIDATION_ERROR", "page 必须大于等于 1")
    filters = []
    if status is not None:
        filters.append(RiskReview.status == status.value)
    total = db.scalar(select(func.count(RiskReview.id)).where(*filters)) or 0
    reviews = db.scalars(
        _review_stmt()
        .where(*filters)
        .order_by(RiskReview.created_at.desc(), RiskReview.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return RiskReviewPage(
        items=[RiskReviewOut.model_validate(review) for review in reviews],
        pagination=build_pagination(total=total, page=page, page_size=page_size),
    )


def review_risk_review(
    db: Session,
    review_id: int,
    admin: User,
    payload: RiskReviewAction,
) -> RiskReviewOut:
    review = db.get(RiskReview, review_id)
    if review is None:
        raise AppError(404, "RISK_REVIEW_NOT_FOUND", "风险复核记录不存在")
    review.status = RiskReviewStatus.reviewed.value
    review.admin_note = payload.admin_note.strip() or None
    review.reviewer = admin
    review.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    return RiskReviewOut.model_validate(review)
