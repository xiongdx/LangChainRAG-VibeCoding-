"""回答前的证据充分性判定。

检索命中不等于知识库能够回答。这个模块让一个低温度 LLM 只做
"证据是否足够"的二分类，回答生成只有在判定通过后才会发生。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Sequence

from langchain_openai import ChatOpenAI

from app.config import get_settings


Candidate = tuple[str, str, dict, float]

DEFAULT_REFUSAL_ANSWER = (
    "抱歉，现有知识库资料中缺少足够证据，无法可靠回答这个问题。"
    "你可以补充适用对象、年份或具体制度名称后再试。"
)

EVIDENCE_JUDGE_SYSTEM = """你是研究生规章问答系统的证据审查器，只判断给定资料能否支持回答，不负责回答问题。

判定规则：
1. 只有当证据直接支持问题中所有关键条件和结论时，can_answer 才能为 true。
2. 不得使用常识、记忆或推测补齐资料没有写明的信息。
3. 涉及“今年/当前/最新”、具体名单、具体日期、金额、比例、资格或流程时，证据必须明确给出相应信息。
4. 仅主题相似、只支持部分子问题、适用对象或年份不一致，均应判定为 false。
5. “资料没有证据”不等于“现实中不存在”，reason 只能说明资料是否充分。
6. relevant_chunk_ids 只能填写下方候选证据中出现的片段编号。

只输出一个 JSON 对象，不要使用 Markdown：
{"can_answer": true, "confidence": 0.0, "reason": "简短理由", "relevant_chunk_ids": ["片段编号"]}
"""


@dataclass(frozen=True)
class EvidenceAssessment:
    """证据闸门的结构化结果。"""

    can_answer: bool
    confidence: float
    reason: str
    relevant_chunk_ids: tuple[str, ...] = ()


def _get_judge_llm() -> ChatOpenAI:
    settings = get_settings()
    return ChatOpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        temperature=0,
        max_tokens=settings.refusal_judge_max_tokens,
        streaming=False,
    )


def _format_candidates(candidates: Sequence[Candidate], max_chars: int) -> str:
    """为审查器生成有边界的证据文本，避免提示词无限增长。"""
    parts: list[str] = []
    used = 0

    for chunk_id, content, metadata, score in candidates:
        source = metadata.get("source_file") or metadata.get("source") or "未知来源"
        section = metadata.get("section") or ""
        scope = metadata.get("scope") or ""
        page_start = metadata.get("page_start")
        page_end = metadata.get("page_end")
        page = ""
        if page_start is not None:
            page = str(page_start) if not page_end or page_end == page_start else f"{page_start}-{page_end}"

        header = (
            f"片段编号: {chunk_id}\n来源: {source}\n条款/章节: {section}\n"
            f"适用范围: {scope}\n页码: {page}\n检索分数: {score:.6f}\n内容: "
        )
        remaining = max_chars - used - len(header)
        if remaining <= 0:
            break
        piece = header + content[:remaining]
        parts.append(piece)
        used += len(piece)
        if used >= max_chars:
            break

    return "\n\n---\n\n".join(parts)


def _response_text(response: Any) -> str:
    content = getattr(response, "content", response)
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        return "".join(
            str(item.get("text", "")) if isinstance(item, dict) else str(item)
            for item in content
        ).strip()
    return str(content).strip()


def _parse_json_object(text: str) -> dict:
    """兼容代码块包裹，但拒绝无法解析或非对象输出。"""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        raise ValueError("证据审查器没有返回 JSON 对象")
    data = json.loads(match.group(0))
    if not isinstance(data, dict):
        raise ValueError("证据审查结果必须是 JSON 对象")
    return data


def _coerce_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "yes", "1"}:
            return True
        if normalized in {"false", "no", "0"}:
            return False
    raise ValueError("can_answer 必须是布尔值")


async def assess_evidence(
    question: str,
    candidates: Sequence[Candidate],
    *,
    llm: Any | None = None,
) -> EvidenceAssessment:
    """判定候选证据是否足以回答问题。

    无候选证据时直接拒答，不调用模型。审查器异常时默认安全拒答；可以通过
    ``REFUSAL_FAIL_CLOSED=false`` 改为放行，便于临时降级排障。
    """
    settings = get_settings()
    if not candidates:
        return EvidenceAssessment(False, 1.0, "未检索到可用证据")

    evidence = _format_candidates(candidates, settings.refusal_max_evidence_chars)
    messages = [
        {"role": "system", "content": EVIDENCE_JUDGE_SYSTEM},
        {
            "role": "user",
            "content": f"用户问题：\n{question.strip()}\n\n候选证据：\n{evidence}",
        },
    ]

    try:
        response = await (llm or _get_judge_llm()).ainvoke(messages)
        data = _parse_json_object(_response_text(response))
        can_answer = _coerce_bool(data.get("can_answer"))
        confidence = max(0.0, min(1.0, float(data.get("confidence", 0.0))))
        reason = str(data.get("reason") or "证据审查器未给出理由").strip()[:300]

        valid_ids = {candidate[0] for candidate in candidates}
        raw_ids = data.get("relevant_chunk_ids") or []
        if not isinstance(raw_ids, list):
            raw_ids = []
        relevant_ids = tuple(
            chunk_id
            for chunk_id in dict.fromkeys(str(item) for item in raw_ids)
            if chunk_id in valid_ids
        )

        # 声称可答却没有指出任何证据时不放行，避免无依据生成。
        if can_answer and not relevant_ids:
            return EvidenceAssessment(False, confidence, "审查器未指定可支持回答的证据")

        return EvidenceAssessment(can_answer, confidence, reason, relevant_ids)
    except Exception as exc:
        if not settings.refusal_fail_closed:
            return EvidenceAssessment(
                True,
                0.0,
                f"证据审查不可用，已按配置降级放行: {type(exc).__name__}",
                tuple(candidate[0] for candidate in candidates),
            )
        return EvidenceAssessment(
            False,
            0.0,
            f"证据审查不可用，已安全拒答: {type(exc).__name__}",
        )


def select_relevant_candidates(
    candidates: Sequence[Candidate],
    assessment: EvidenceAssessment,
) -> list[Candidate]:
    """只保留审查器确认与答案相关的证据，并维持原检索顺序。"""
    relevant_ids = set(assessment.relevant_chunk_ids)
    if not relevant_ids:
        return []
    return [candidate for candidate in candidates if candidate[0] in relevant_ids]
