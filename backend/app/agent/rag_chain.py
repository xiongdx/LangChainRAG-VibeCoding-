"""RAG 核心链 — 编排检索、证据审查和回答生成流程。"""

import asyncio
from typing import AsyncIterator, Tuple
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from app.config import get_settings
from app.rag import hybrid_search

from .context_assembler import assemble_context
from .answer_validator import validate_answer_citations
from .clarification import detect_clarification
from .query_rewriter import rewrite_query
from .refusal import assess_evidence, select_relevant_candidates

settings = get_settings()


def _get_llm(streaming: bool = True) -> ChatOpenAI:
    """获取 LLM 实例"""
    return ChatOpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
        streaming=streaming,
    )


async def _generate_validated_answer(
    prompt_template: str,
    question: str,
    citations: list[dict],
) -> tuple[str, list[dict], str | None]:
    """Generate off-stream so invalid citation markers never reach the client."""
    validation_reason = None
    for attempt in range(2):
        extra = ""
        if attempt:
            extra = (
                "\n\n上一次输出没有通过引用校验。每个事实结论后必须使用现有的 [N] 编号；"
                "不得省略引用、虚构编号或自行书写来源名称。"
            )
        prompt = ChatPromptTemplate.from_messages([("system", prompt_template + extra)])
        chain = prompt | _get_llm(streaming=False) | StrOutputParser()
        answer = await chain.ainvoke({"question": question})
        validated = validate_answer_citations(answer, citations)
        if validated.valid:
            return validated.answer, validated.citations, None
        validation_reason = validated.reason
    return "", [], validation_reason


def _answer_chunks(answer: str, size: int = 96) -> list[str]:
    return [answer[index:index + size] for index in range(0, len(answer), size)]


def _contextual_question(question: str, history_messages: list | None) -> str:
    """Combine a user's reply with the original question after a clarification turn."""
    if not history_messages:
        return question
    for index in range(len(history_messages) - 2, -1, -1):
        message = history_messages[index]
        if message.get("role") != "assistant" or message.get("action") != "clarify":
            continue
        original = next(
            (
                item.get("content", "").strip()
                for item in reversed(history_messages[:index])
                if item.get("role") == "user" and item.get("content", "").strip()
            ),
            "",
        )
        if original:
            return f"原问题：{original}\n用户补充：{question.strip()}"
    return question


async def retrieve_and_generate(
    question: str,
    conversation_id: str = None,
    history_messages: list = None,
) -> AsyncIterator[Tuple[str, dict]]:
    """完整的 RAG 流水线 — 检索 + 生成，异步流式返回

    Yields:
        ("token", {"token": "..."})
        ("citation", {"chunk_id": "...", ...})
        ("metadata", {...})
        ("done", {...})
        ("error", {"message": "..."})
    """
    try:
        if not settings.llm_configured:
            yield ("error", {
                "message": (
                    "LLM 未配置，无法执行问答和证据审查。"
                    "请在根目录 .env 中填写 LLM_BASE_URL、LLM_API_KEY 和 LLM_MODEL。"
                )
            })
            return

        effective_question = _contextual_question(question, history_messages)

        # Step 1: 查询改写
        query_variants = await rewrite_query(effective_question, history_messages)

        # Step 2: 混合检索 (并行搜索所有变体)
        fused: dict[str, dict] = {}

        search_tasks = [hybrid_search(v, top_k=settings.retrieval_top_k) for v in query_variants]
        results_list = await asyncio.gather(*search_tasks, return_exceptions=True)

        for results in results_list:
            if isinstance(results, Exception):
                continue
            for rank, (chunk_id, content, metadata, score) in enumerate(results, start=1):
                entry = fused.setdefault(
                    chunk_id,
                    {"content": content, "metadata": metadata, "score": score, "rrf": 0.0},
                )
                entry["rrf"] += 1.0 / (60 + rank)
                entry["score"] = max(entry["score"], score)

        all_candidates = [
            (chunk_id, value["content"], value["metadata"], value["score"])
            for chunk_id, value in sorted(
                fused.items(), key=lambda item: (-item[1]["rrf"], item[0])
            )
        ]

        # Step 3: 重排序 (本地模型需要下载，暂时跳过，取 Top-K 直接使用)
        # 待 bge-reranker-v2-m3 下载完成后可启用
        # reranked = await rerank(...)
        reranked = all_candidates[:settings.rerank_top_k]

        # Step 4: 证据充分性闸门。检索命中只代表相似，不能直接证明问题可答。
        deterministic_clarification = detect_clarification(effective_question, reranked)
        if deterministic_clarification is not None:
            from .refusal import EvidenceAssessment

            assessment = EvidenceAssessment(
                False,
                1.0,
                deterministic_clarification.reason,
                tuple(candidate[0] for candidate in reranked),
                "clarify",
                deterministic_clarification.question,
                deterministic_clarification.missing_fields,
            )
        elif settings.refusal_enabled:
            assessment = await assess_evidence(effective_question, reranked)
        else:
            from .refusal import EvidenceAssessment

            assessment = EvidenceAssessment(
                True,
                1.0,
                "证据审查已关闭",
                tuple(candidate[0] for candidate in reranked),
            )

        if assessment.action == "clarify":
            clarification = assessment.clarification_question or "请补充问题中的适用对象或时间范围。"
            yield ("token", {"token": clarification})
            metadata = {
                "action": "clarify",
                "retrieval_count": len(all_candidates),
                "rerank_count": len(reranked),
                "query_variants": len(query_variants),
                "citations_count": 0,
                "refused": False,
                "refusal_reason": None,
                "clarification_question": clarification,
                "missing_fields": list(assessment.missing_fields),
                "evidence_confidence": assessment.confidence,
            }
            yield ("metadata", metadata)
            yield ("done", {"answer": clarification, "citations": [], **metadata})
            return

        if not assessment.can_answer:
            refusal_answer = settings.refusal_answer
            yield ("token", {"token": refusal_answer})
            yield ("metadata", {
                "action": "refuse",
                "retrieval_count": len(all_candidates),
                "rerank_count": len(reranked),
                "query_variants": len(query_variants),
                "citations_count": 0,
                "refused": True,
                "refusal_reason": assessment.reason,
                "evidence_confidence": assessment.confidence,
            })
            yield ("done", {
                "answer": refusal_answer,
                "citations": [],
                "action": "refuse",
                "refused": True,
                "refusal_reason": assessment.reason,
                "evidence_confidence": assessment.confidence,
            })
            return

        # 审查器指出的相关片段才允许进入 Prompt 和引用，避免把无关 Top-K 当依据。
        reranked = select_relevant_candidates(reranked, assessment)

        # Step 5: 上下文组装
        prompt_template, citations = assemble_context(reranked, history_messages)

        # Step 6: 先完成生成和引用校验，再以 SSE 分块发送，避免无效来源已显示后无法撤回。
        full_answer, citations, validation_error = await _generate_validated_answer(
            prompt_template, effective_question, citations
        )
        if validation_error:
            refusal_answer = settings.refusal_answer
            reason = f"回答引用校验失败，已安全拒答：{validation_error}"
            yield ("token", {"token": refusal_answer})
            yield ("metadata", {
                "action": "refuse",
                "retrieval_count": len(all_candidates),
                "rerank_count": len(reranked),
                "query_variants": len(query_variants),
                "citations_count": 0,
                "refused": True,
                "refusal_reason": reason,
                "evidence_confidence": assessment.confidence,
            })
            yield ("done", {
                "answer": refusal_answer,
                "citations": [],
                "action": "refuse",
                "refused": True,
                "refusal_reason": reason,
            })
            return

        for token in _answer_chunks(full_answer):
            yield ("token", {"token": token})

        # 发送引用信息
        for citation in citations:
            yield ("citation", citation)

        # 发送元数据和完成信号
        yield ("metadata", {
            "action": "answer",
            "retrieval_count": len(all_candidates),
            "rerank_count": len(reranked),
            "query_variants": len(query_variants),
            "citations_count": len(citations),
            "refused": False,
            "refusal_reason": assessment.reason,
            "evidence_confidence": assessment.confidence,
        })

        yield ("done", {
            "answer": full_answer,
            "citations": citations,
            "action": "answer",
            "refused": False,
        })

    except Exception as e:
        yield ("error", {"message": f"处理出错: {str(e)}"})
