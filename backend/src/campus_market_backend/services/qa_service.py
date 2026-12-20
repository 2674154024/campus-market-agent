"""校园交易问答：知识库检索 + 可溯源回答。"""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from campus_market_backend.core.config import settings
from campus_market_backend.models import User
from campus_market_backend.schemas.assistant import QARequest, QAResult, QASource
from campus_market_backend.services import agent_registry, knowledge_base, llm_provider
from campus_market_backend.services.assistant_common import (
    AssistantContext,
    load_assistant_context,
)

logger = logging.getLogger(__name__)

_MIN_RULE_SCORE = 0.12
_NO_BASIS_ANSWER = (
    "暂无可靠依据。知识库中没有与该问题足够相关的内容，"
    "建议咨询学校相关部门、学院辅导员或平台管理员，"
    "不要轻信站外口头承诺。"
)
_QA_SYSTEM_PROMPT = """你是校园二手交易问答助手。
只能依据下面提供的知识库片段回答用户问题，不得补充片段之外的事实或编造来源。
如果片段不足以回答问题，必须回答“暂无可靠依据”，并给出谨慎的通用建议。
回答使用简洁中文，必要时用引号标出所依据的片段标题。
不要输出 Markdown 代码块。"""


def _sources(matches: list[knowledge_base.KnowledgeMatch]) -> list[QASource]:
    return [
        QASource(
            document=match.chunk.document,
            section=match.chunk.section,
            chunk_id=match.chunk.id,
            score=round(match.score, 4),
            excerpt=match.chunk.excerpt,
        )
        for match in matches
    ]


def _fallback_answer(matches: list[knowledge_base.KnowledgeMatch]) -> str:
    parts = []
    for index, match in enumerate(matches[:3], start=1):
        parts.append(
            f"{index}. 《{match.chunk.document} · {match.chunk.section}》："
            f"{match.chunk.excerpt}"
        )
    body = "\n".join(parts)
    return (
        f"根据校园交易知识库，相关要点如下：\n{body}\n\n"
        "以上内容仅供参考，请结合平台规则和实际情况判断。"
    )


def _context_prompt(context: AssistantContext | None) -> str:
    if context is None:
        return "未指定具体商品或需求。"
    target = context.target
    lines = [
        f"标的类型：{'商品' if context.is_item else '求购需求'}",
        f"标的标题：{context.target_label}",
        f"分类：{target.category_name or '未填写'}",
        f"描述：{context.description[:300] or '未填写'}",
        f"用户角色：{context.role_label}",
    ]
    return "\n".join(lines)


def _qa_trace(
    result: QAResult,
    matches: list[knowledge_base.KnowledgeMatch],
) -> QAResult:
    top_score = matches[0].score if matches else None
    provider = str(llm_provider.status().get("label", "大模型"))
    steps = [
        agent_registry.trace_step(
            "communication_assistant",
            "知识库检索",
            (
                f"在校园交易知识库中召回 {len(matches)} 个片段，最高相关度 {top_score:.2f}。"
                if matches
                else "未在知识库中检索到可用片段。"
            ),
            status="completed" if matches else "fallback",
        ),
        agent_registry.trace_step(
            "communication_assistant",
            "生成回答",
            (
                f"由 {provider} 基于召回片段生成回答，并标注依据。"
                if result.mode == "llm"
                else "未调用大模型，使用规则片段回答并降级提示。"
            ),
            status="completed" if result.mode == "llm" else "fallback",
            provider=provider if result.mode == "llm" else None,
        ),
        agent_registry.trace_step(
            "communication_assistant",
            "来源标注",
            f"返回 {len(result.sources)} 条可追溯来源。",
            status="completed" if result.sources else "skipped",
        ),
    ]
    trace = agent_registry.build_trace(
        "知识问答工作流",
        result.answer[:200],
        steps,
    )
    return result.model_copy(update={"agent_trace": trace})


def answer_question(
    db: Session,
    actor: User,
    request: QARequest,
    *,
    context: AssistantContext | None = None,
) -> QAResult:
    """检索知识库并回答交易问题；模型不可用时使用可追溯的规则片段。"""
    current_context = context
    if current_context is None and (request.item_id or request.demand_id):
        current_context = load_assistant_context(
            db,
            actor,
            item_id=request.item_id,
            demand_id=request.demand_id,
            required=True,
        )

    query = request.question.strip()
    if current_context is not None:
        query = (
            f"{current_context.target_label} "
            f"{current_context.target.category_name or ''} "
            f"{query}"
        )

    search = knowledge_base.search_knowledge(query, top_k=4, db=db)
    matches = search.matches
    if not matches:
        return _qa_trace(
            QAResult(
                question=request.question,
                answer=_NO_BASIS_ANSWER,
                sources=[],
                mode="rule",
                warnings=["知识库中没有检索到相关内容。"],
            ),
            matches,
        )

    source_items = _sources(matches)
    warnings: list[str] = []
    if matches[0].score < _MIN_RULE_SCORE:
        warnings.append("知识库匹配度较低，请核对来源后谨慎参考。")
        if not llm_provider.is_available():
            return _qa_trace(
                QAResult(
                    question=request.question,
                    answer=_NO_BASIS_ANSWER,
                    sources=source_items,
                    mode="rule",
                    warnings=warnings,
                ),
                matches,
            )

    if not llm_provider.is_available():
        warnings.append("当前未配置可用的大模型，已使用知识库片段回答。")
        return _qa_trace(
            QAResult(
                question=request.question,
                answer=_fallback_answer(matches),
                sources=source_items,
                mode="rule",
                warnings=warnings,
            ),
            matches,
        )

    prompt_chunks = "\n\n".join(
        f"[{index}] 《{match.chunk.document} · {match.chunk.section}》\n"
        f"{match.chunk.content}"
        for index, match in enumerate(matches, start=1)
    )
    messages = [
        {"role": "system", "content": _QA_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"问题：{request.question}\n\n"
                f"当前标的：\n{_context_prompt(current_context)}\n\n"
                f"知识库片段：\n{prompt_chunks or '（无）'}"
            ),
        },
    ]
    try:
        answer = llm_provider.chat(
            messages,
            temperature=settings.llm_temperature,
            max_tokens=min(settings.llm_max_tokens, 900),
        ).strip()
    except Exception as exc:  # noqa: BLE001 - 任何模型故障都回退到知识库片段
        logger.warning("交易问答模型调用失败，回退到知识库片段: %s", exc)
        warnings.append("大模型调用失败，已使用知识库片段回答。")
        return _qa_trace(
            QAResult(
                question=request.question,
                answer=_fallback_answer(matches),
                sources=source_items,
                mode="rule",
                warnings=warnings,
            ),
            matches,
        )

    if not answer:
        warnings.append("大模型返回为空，已使用知识库片段回答。")
        return _qa_trace(
            QAResult(
                question=request.question,
                answer=_fallback_answer(matches),
                sources=source_items,
                mode="rule",
                warnings=warnings,
            ),
            matches,
        )

    return _qa_trace(
        QAResult(
            question=request.question,
            answer=answer,
            sources=source_items,
            mode="llm",
            warnings=warnings,
        ),
        matches,
    )
