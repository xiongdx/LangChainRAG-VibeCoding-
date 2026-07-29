"""文档加载器 — 支持 PDF, DOCX, TXT, MD, CSV 多种格式"""

import os
import chardet
import pandas as pd
from typing import List
from langchain_core.documents import Document


def load_document(file_path: str, file_type: str) -> List[Document]:
    """根据文件类型加载文档，返回 LangChain Document 列表"""

    if file_type == "pdf":
        return _load_pdf(file_path)
    elif file_type == "docx":
        return _load_docx(file_path)
    elif file_type in ("txt", "md"):
        return _load_text(file_path)
    elif file_type == "csv":
        return _load_csv(file_path)
    else:
        raise ValueError(f"不支持的文件类型: {file_type}")


def _load_pdf(file_path: str) -> List[Document]:
    """使用 PyMuPDF 加载 PDF，保留页码信息"""
    import fitz  # PyMuPDF

    docs = []
    doc = fitz.open(file_path)
    filename = os.path.basename(file_path)

    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text()
        if text.strip():
            docs.append(Document(
                page_content=text,
                metadata={
                    "source": filename,
                    "page": page_num + 1,
                    "file_type": "pdf",
                }
            ))

    doc.close()
    return docs


def _load_docx(file_path: str) -> List[Document]:
    """使用 python-docx 加载 Word 文档"""
    from docx import Document as DocxDocument

    doc = DocxDocument(file_path)
    filename = os.path.basename(file_path)

    # 合并所有段落为一个文档
    paragraphs = []
    for para in doc.paragraphs:
        if para.text.strip():
            paragraphs.append(para.text)

    full_text = "\n".join(paragraphs)

    if full_text.strip():
        return [Document(
            page_content=full_text,
            metadata={"source": filename, "file_type": "docx"}
        )]

    return []


def _load_text(file_path: str) -> List[Document]:
    """加载纯文本 / Markdown 文件，自动检测编码"""
    filename = os.path.basename(file_path)

    # 检测编码
    with open(file_path, "rb") as f:
        raw = f.read()
        result = chardet.detect(raw)
        encoding = result["encoding"] or "utf-8"

    with open(file_path, "r", encoding=encoding, errors="replace") as f:
        text = f.read()

    file_type = "md" if file_path.endswith(".md") else "txt"

    if text.strip():
        return [Document(
            page_content=text,
            metadata={"source": filename, "file_type": file_type}
        )]

    return []


def _load_csv(file_path: str) -> List[Document]:
    """加载 CSV 文件，将每行转为 '列名: 值' 格式"""
    filename = os.path.basename(file_path)

    # 检测编码
    with open(file_path, "rb") as f:
        raw = f.read()
        result = chardet.detect(raw)
        encoding = result["encoding"] or "utf-8"

    df = pd.read_csv(file_path, encoding=encoding)

    documents = []
    for idx, row in df.iterrows():
        parts = [f"{col}: {val}" for col, val in row.items() if pd.notna(val)]
        text = "\n".join(parts)
        if text.strip():
            documents.append(Document(
                page_content=text,
                metadata={"source": filename, "row": idx + 1, "file_type": "csv"}
            ))

    return documents
