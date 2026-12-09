"""查询改写器 — 使用 LLM 将用户问题改写为更精准的检索查询"""

import json
from collections import OrderedDict
from langchain_openai import ChatOpenAI
from app.config import get_settings

settings = get_settings()
_QUERY_CACHE: OrderedDict[str, tuple[str, ...]] = OrderedDict()
_QUERY_CACHE_MAX = 256


def _get_llm() -> ChatOpenAI:
    """获取 LLM 实例"""
    return ChatOpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        temperature=0,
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


def deterministic_variants(query: str) -> list[str]:
    """Add stable domain terminology without inserting facts or expected answers."""
    normalized = "".join(query.lower().split())
    variants: list[str] = []
    if "综测" in normalized and any(value in normalized for value in ("权重", "比例")):
        variants.append("综合测评 M2专业理论知识 M3科研能力 M4科技竞赛 M5实践活动 权重比例")
    if any(value in normalized for value in ("票找不到", "票丢", "票据丢失", "票遗失")):
        variants.append("票据丢失 增值税发票 城市间差旅交通票据 补充材料 处理办法")
    if "多少度电" in normalized or "水电费补贴" in normalized:
        variants.append("西电学籍 本科 硕士 博士 水电费补贴 电费补贴标准")
    if "两份成果要求" in normalized and "竞赛" in normalized:
        variants.append("申请学位成果要求 毕业论文成果要求 竞赛获奖 排名条件")
    return variants


async def rewrite_query(query: str, history_messages: list | None = None) -> list[str]:
    """将用户查询改写为多个检索变体

    Args:
        query: 用户原始问题

    Returns:
        改写后的查询变体列表 (包含原始问题)
    """
    history = history_messages[-5:] if history_messages else []
    history_text = "\n".join(
        f"{'用户' if item.get('role') == 'user' else '助手'}: {item.get('content', '')}"
        for item in history
    )
    cache_key = f"{history_text}\n当前问题: {query.strip()}"
    cached = _QUERY_CACHE.get(cache_key)
    if cached is not None:
        _QUERY_CACHE.move_to_end(cache_key)
        return list(cached)

    stable_variants = deterministic_variants(query)
    messages = [
        {"role": "system", "content": QUERY_REWRITE_SYSTEM},
        {
            "role": "user",
            "content": (
                f"对话历史：\n{history_text or '（无）'}\n\n当前问题：{query}\n"
                "如果当前问题是在回答上一轮追问，请将必要条件与原问题合并成可独立检索的查询。"
            ),
        },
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
        normalized = [query, *stable_variants]
        for variant in variants:
            if isinstance(variant, str) and variant.strip() and variant.strip() not in normalized:
                normalized.append(variant.strip())
        result = tuple(dict.fromkeys(normalized[:4]))
        _QUERY_CACHE[cache_key] = result
        _QUERY_CACHE.move_to_end(cache_key)
        while len(_QUERY_CACHE) > _QUERY_CACHE_MAX:
            _QUERY_CACHE.popitem(last=False)
        return list(result)
    except Exception:
        # 改写失败时返回原始查询
        return list(dict.fromkeys([query, *stable_variants]))
