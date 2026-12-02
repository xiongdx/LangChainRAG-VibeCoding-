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


QUERY_REWRITE_SYSTEM = """你是西电杭州研究院研究生规章知识库的查询改写器。知识库涵盖毕业与学位、综合测评、科研与实践活动、学业奖学金、财务报销、违纪处分等主题。
请将用户的问题改写为更精确的检索查询，以便在规章、通知和说明材料中找到直接证据。

改写规则：
1. 保留原始问题的核心意图
2. 补充制度中的正式术语和必要同义词
3. 将口语化表达转为正式表达
4. 拆分复合问题为多个单一问题
5. 保留问题中的年级、年份、培养层次、奖项等级等适用条件，不得自行添加条件
6. 不要回答问题，也不要臆造制度名称、金额、比例、日期或流程

请只输出 JSON 格式，不要有其他内容：
{"variants": ["改写查询1", "改写查询2"]}"""


async def rewrite_query(query: str) -> list[str]:
    """将用户查询改写为多个检索变体

    Args:
        query: 用户原始问题

    Returns:
        改写后的查询变体列表 (包含原始问题)
    """
    messages = [
        {"role": "system", "content": QUERY_REWRITE_SYSTEM},
        {"role": "user", "content": f"请改写以下查询: {query}"},
    ]

    try:
        llm = _get_llm()
        response = await llm.ainvoke(messages)
        content = response.content.strip()

        # 提取 JSON
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]

        data = json.loads(content)
        variants = data.get("variants", [])
        if not isinstance(variants, list):
            return [query]

        # 原问题始终参与检索；模型改写只能补充，不能替换用户条件。
        normalized = [query]
        for variant in variants:
            if isinstance(variant, str) and variant.strip() and variant.strip() not in normalized:
                normalized.append(variant.strip())
        return normalized[:3]
    except Exception:
        # 改写失败时返回原始查询
        return [query]
