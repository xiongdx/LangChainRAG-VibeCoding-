"""查询改写器 — 使用 LLM 将用户问题改写为更精准的检索查询"""

import json
from langchain_openai import ChatOpenAI
from app.config import get_settings

settings = get_settings()


def _get_llm() -> ChatOpenAI:
    """获取 LLM 实例"""
    return ChatOpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        temperature=0.1,
        max_tokens=512,
    )


QUERY_REWRITE_SYSTEM = """你是一个电商领域的查询改写专家。用户会输入关于商品、订单、售后等方面的问题。
请将用户的问题改写为2-3个更精确的检索查询变体，以便在知识库中更准确地找到相关内容。

改写规则：
1. 保留原始问题的核心意图
2. 补充可能的同义词和相关术语
3. 将口语化表达转为正式表达
4. 拆分复合问题为多个单一问题
5. 电商场景下，适当增加"商品"、"订单"、"售后"等领域词

请只输出 JSON 格式，不要有其他内容：
{"variants": ["改写查询1", "改写查询2", "改写查询3"]}"""


async def rewrite_query(query: str) -> list[str]:
    """将用户查询改写为多个检索变体

    Args:
        query: 用户原始问题

    Returns:
        改写后的查询变体列表 (包含原始问题)
    """
    llm = _get_llm()

    messages = [
        {"role": "system", "content": QUERY_REWRITE_SYSTEM},
        {"role": "user", "content": f"请改写以下查询: {query}"},
    ]

    try:
        response = await llm.ainvoke(messages)
        content = response.content.strip()

        # 提取 JSON
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]

        data = json.loads(content)
        variants = data.get("variants", [query])
        return variants if variants else [query]
    except Exception:
        # 改写失败时返回原始查询
        return [query]
