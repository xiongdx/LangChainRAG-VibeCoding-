"""回答前的证据充分性判定。

检索命中不等于知识库能够回答。这个模块让一个低温度 LLM 只做
"证据是否足够"的二分类，回答生成只有在判定通过后才会发生。
"""

from __future__ import annotations

import json
import hashlib
import re
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Literal, Sequence

from langchain_openai import ChatOpenAI

from app.config import get_settings


Candidate = tuple[str, str, dict, float]

DEFAULT_REFUSAL_ANSWER = (
    "抱歉，现有知识库资料中缺少足够证据，无法可靠回答这个问题。"
    "你可以补充适用对象、年份或具体制度名称后再试。"
)

EVIDENCE_JUDGE_SYSTEM = """你是研究生规章问答系统的证据审查器，只判断下一步应当回答、追问还是拒答，不负责回答问题。

判定规则：
1. action 只能为 answer、clarify、refuse。
2. 证据直接支持问题中所有关键条件和结论时选择 answer。
3. 资料可能支持回答，但缺少年级、年份、培养层次、身份或事项类别等用户条件，且补充该条件后即可继续时选择 clarify；给出一个具体、可直接回答的 clarification_question。
4. 资料本身缺少答案、查询个人记录或超出知识库范围时选择 refuse。不得把资料缺失伪装成追问。
5. 不得使用常识、记忆或推测补齐资料没有写明的信息。
6. 用户问题中给出的年级、身份、持证情况、排名等属于用户输入，不要求候选资料再次证明；只判断资料能否据此给出结论。
7. 涉及“今年/当前/最新”、具体名单、具体日期、金额、比例、资格或流程时，证据必须明确给出相应信息。
8. 仅主题相似、只支持部分子问题、适用对象或年份不一致，不能选择 answer。
9. “资料没有证据”不等于“现实中不存在”，reason 只能说明资料是否充分。
10. relevant_chunk_ids 只能填写下方候选证据中出现的片段编号。

只输出一个 JSON 对象，不要使用 Markdown：
{"action": "answer", "confidence": 0.0, "reason": "简短理由", "relevant_chunk_ids": ["片段编号"], "clarification_question": null, "missing_fields": []}
"""

EvidenceAction = Literal["answer", "clarify", "refuse"]
_ASSESSMENT_CACHE: OrderedDict[str, "EvidenceAssessment"] = OrderedDict()
_ASSESSMENT_CACHE_MAX = 256


@dataclass(frozen=True)
class EvidenceAssessment:
    """证据闸门的结构化结果。"""

    can_answer: bool
    confidence: float
    reason: str
    relevant_chunk_ids: tuple[str, ...] = ()
    action: EvidenceAction | None = None
    clarification_question: str | None = None
    missing_fields: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        # Keep the old constructor compatible while making the action explicit.
        if self.action is None:
            object.__setattr__(self, "action", "answer" if self.can_answer else "refuse")


def _cache_key(question: str, candidates: Sequence[Candidate]) -> str:
    evidence = "\n".join(f"{item[0]}\0{item[1]}" for item in candidates)
    payload = f"{question.strip()}\n{evidence}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _cache_get(key: str) -> EvidenceAssessment | None:
    assessment = _ASSESSMENT_CACHE.get(key)
    if assessment is not None:
        _ASSESSMENT_CACHE.move_to_end(key)
    return assessment


def _cache_put(key: str, assessment: EvidenceAssessment) -> None:
    _ASSESSMENT_CACHE[key] = assessment
    _ASSESSMENT_CACHE.move_to_end(key)
    while len(_ASSESSMENT_CACHE) > _ASSESSMENT_CACHE_MAX:
        _ASSESSMENT_CACHE.popitem(last=False)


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

    # Production calls are cached by the exact question and evidence snapshot. This removes
    # repeated LLM classification drift without hiding retrieval changes.
    cache_key = _cache_key(question, candidates)
    if llm is None:
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached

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
        raw_action = str(data.get("action") or "").strip().lower()
        if raw_action not in {"answer", "clarify", "refuse"}:
            # Backwards compatibility with an older judge prompt/provider response.
            raw_action = "answer" if _coerce_bool(data.get("can_answer")) else "refuse"
        action: EvidenceAction = raw_action  # type: ignore[assignment]
        can_answer = action == "answer"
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

        clarification_question = None
        missing_fields: tuple[str, ...] = ()
        if action == "clarify":
            clarification_question = str(data.get("clarification_question") or "").strip()[:300]
            raw_fields = data.get("missing_fields") or []
            if isinstance(raw_fields, list):
                missing_fields = tuple(
                    item for item in dict.fromkeys(str(value).strip() for value in raw_fields) if item
                )[:8]
            if not clarification_question:
                action = "refuse"
                reason = "证据审查器要求追问，但未给出具体问题"

        # 声称可答却没有指出任何证据时不放行，避免无依据生成。
        if can_answer and not relevant_ids:
            return EvidenceAssessment(False, confidence, "审查器未指定可支持回答的证据")

        assessment = EvidenceAssessment(
            action == "answer",
            confidence,
            reason,
            relevant_ids,
            action,
            clarification_question,
            missing_fields,
        )
        if llm is None:
            _cache_put(cache_key, assessment)
        return assessment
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
