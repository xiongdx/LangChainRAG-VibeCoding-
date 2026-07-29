"""RAG 核心链 — 编排完整的检索增强生成流程"""

import asyncio
import json
from typing import AsyncIterator, Tuple, List
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from app.config import get_settings
from app.rag.query_rewriter import rewrite_query
from app.rag.hybrid_retriever import hybrid_search
from app.rag.reranker import rerank
from app.rag.context_assembler import assemble_context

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

        # Step 4: 上下文组装
        prompt_template, citations = assemble_context(reranked, history_messages)

        # Step 5: 流式 LLM 生成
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
        })

        yield ("done", {
            "answer": full_answer,
            "citations": citations,
        })

    except Exception as e:
        yield ("error", {"message": f"处理出错: {str(e)}"})
