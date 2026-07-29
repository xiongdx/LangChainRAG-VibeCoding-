"""中文智能文本分块器"""

from typing import List
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.config import get_settings

settings = get_settings()

# 中文友好的分隔符
CHINESE_SEPARATORS = [
    "\n\n",     # 段落分隔
    "\n",       # 换行
    "。",       # 中文句号 (句子边界)
    "；",       # 中文分号
    "？",       # 中文问号
    "！",       # 中文感叹号
    "，",       # 中文逗号
    ".",        # 英文句号
    ";",        # 英文分号
    " ",        # 空格 (最后手段)
]


def get_text_splitter() -> RecursiveCharacterTextSplitter:
    """获取配置好的文本分块器"""
    return RecursiveCharacterTextSplitter(
        separators=CHINESE_SEPARATORS,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        length_function=len,  # 按字符数计算
        is_separator_regex=False,
    )


def split_documents(documents: List[Document]) -> List[Document]:
    """将文档列表分割为小块"""
    splitter = get_text_splitter()
    chunks = splitter.split_documents(documents)

    # 为每个 chunk 添加序号
    for i, chunk in enumerate(chunks):
        chunk.metadata["chunk_index"] = i
        chunk.metadata["char_count"] = len(chunk.page_content)

    return chunks
