"""上下文组装器 — 将检索结果组装为 LLM Prompt"""

from typing import List, Tuple


RAG_SYSTEM_PROMPT = """## 角色
你是电商客服助手，专注于回答关于商品、订单、售后、物流等相关问题。

## 规则
1. **仅基于以下知识库内容回答**，不要使用你自己的知识。
2. 如果知识库中没有相关信息，请明确说："抱歉，我无法从知识库中找到相关信息来回答这个问题。"
3. 引用知识库内容时必须使用 **[N]** 格式标注来源编号。
4. 回答要**简洁、准确**，使用中文。
5. 如果多个来源有不同说法，请列出所有观点并标注来源。
6. 对于涉及流程、步骤的问题，请分点列出。

## 知识库内容
{context}

## 对话历史
{history}

## 当前问题
{question}

请回答："""


def assemble_context(
    candidates: List[Tuple[str, str, dict, float]],
    history_messages: list = None,
) -> tuple[str, list[dict]]:
    """组装 LLM 上下文 Prompt

    Args:
        candidates: [(chunk_id, content, metadata, score), ...]
        history_messages: 最近 N 轮对话消息列表

    Returns:
        (formatted_prompt, citations_info)
    """
    # 构建知识库上下文
    context_parts = []
    citations = []

    for i, (chunk_id, content, metadata, score) in enumerate(candidates, start=1):
        source = metadata.get("source", metadata.get("filename", "未知文档"))
        page = metadata.get("page", metadata.get("chunk_index", ""))
        source_info = f"{source}" + (f", 第{page}页" if page else "")

        context_parts.append(f"[{i}] 来源: {source_info}\n内容: {content}")

        citations.append({
            "chunk_id": chunk_id,
            "doc_title": source,
            "content_snippet": content[:200] + ("..." if len(content) > 200 else ""),
            "score": round(score, 4),
        })

    # 构建对话历史
    history_text = ""
    if history_messages:
        recent = history_messages[-6:]  # 最近 3 轮 (6条)
        for msg in recent:
            role_label = "用户" if msg.get("role") == "user" else "助手"
            history_text += f"{role_label}: {msg.get('content', '')}\n"

    if not history_text:
        history_text = "（无历史对话）"

    # 组装最终 Prompt
    prompt = RAG_SYSTEM_PROMPT.format(
        context="\n\n".join(context_parts),
        history=history_text,
        question="{question}",  # 占位符，由 LCEL 填充
    )

    return prompt, citations
