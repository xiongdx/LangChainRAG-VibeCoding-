"""RAG 核心链 — 编排检索、证据审查和回答生成流程。"""

import asyncio
from typing import AsyncIterator, Tuple
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from app.config import get_settings
from app.rag import hybrid_search

from .context_assembler import assemble_context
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

        # Step 1: 查询改写
        query_variants = await rewrite_query(question)

        # Step 2: 混合检索 (并行搜索所有变体)
        all_candidates = []
        seen_ids = set()

        search_tasks = [hybrid_search(v, top_k=settings.retrieval_top_k) for v in query_variants]
        results_list = await asyncio.gather(*search_tasks, return_exceptions=True)

        for results in results_list:
            if isinstance(results, Exception):
                continue
            for chunk_id, content, metadata, score in results:
                if chunk_id not in seen_ids:
                    seen_ids.add(chunk_id)
                    all_candidates.append((chunk_id, content, metadata, score))

        # Step 3: 重排序 (本地模型需要下载，暂时跳过，取 Top-K 直接使用)
        # 待 bge-reranker-v2-m3 下载完成后可启用
        # reranked = await rerank(...)
        reranked = all_candidates[:settings.rerank_top_k]

        # Step 4: 证据充分性闸门。检索命中只代表相似，不能直接证明问题可答。
        if settings.refusal_enabled:
            assessment = await assess_evidence(question, reranked)
        else:
            from .refusal import EvidenceAssessment

            assessment = EvidenceAssessment(
                True,
                1.0,
                "证据审查已关闭",
                tuple(candidate[0] for candidate in reranked),
            )

        if not assessment.can_answer:
            refusal_answer = settings.refusal_answer
            yield ("token", {"token": refusal_answer})
            yield ("metadata", {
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
                "refused": True,
                "refusal_reason": assessment.reason,
                "evidence_confidence": assessment.confidence,
            })
            return

        # 审查器指出的相关片段才允许进入 Prompt 和引用，避免把无关 Top-K 当依据。
        reranked = select_relevant_candidates(reranked, assessment)

        # Step 5: 上下文组装
        prompt_template, citations = assemble_context(reranked, history_messages)

        # Step 6: 流式 LLM 生成
        llm = _get_llm(streaming=True)
        prompt = ChatPromptTemplate.from_messages([
            ("system", prompt_template),
        ])

        chain = prompt | llm | StrOutputParser()

        full_answer = ""

        async for token in chain.astream({"question": question}):
            full_answer += token
            yield ("token", {"token": token})

        # 发送引用信息
        for citation in citations:
            yield ("citation", citation)

        # 发送元数据和完成信号
        yield ("metadata", {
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
            "refused": False,
        })

    except Exception as e:
        yield ("error", {"message": f"处理出错: {str(e)}"})
