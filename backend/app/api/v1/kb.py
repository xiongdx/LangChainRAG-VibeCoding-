"""知识库管理 API (仅管理员)"""

import os
import uuid
import hashlib
import asyncio
from pathlib import PurePosixPath
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.database import get_db
from app.models.user import User
from app.models.kb_document import KBDocument
from app.models.kb_chunk import KBChunk
from app.schemas.kb import (
    DocumentResponse, DocumentListResponse, KBStatsResponse,
    RemoteDocumentResponse, RemoteKBOverviewResponse,
)
from app.dependencies import require_admin
from app.config import get_settings
from app.services.kb_ingestion_service import ingest_document
from app.rag import vector_store
from app.rag.settings import get_rag_settings

settings = get_settings()
router = APIRouter()

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".csv"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
    "text/markdown",
    "text/csv",
}


def _doc_to_response(doc: KBDocument) -> DocumentResponse:
    return DocumentResponse(
        id=doc.id,
        title=doc.title,
        file_name=doc.file_name,
        file_type=doc.file_type,
        file_size=doc.file_size,
        status=doc.status,
        chunk_count=doc.chunk_count or 0,
        char_count=doc.char_count or 0,
        category=doc.category,
        tags=doc.tags,
        created_at=doc.created_at.isoformat() if doc.created_at else None,
    )


@router.post("/documents/upload", status_code=status.HTTP_201_CREATED)
async def upload_documents(
    files: list[UploadFile] = File(..., description="文档文件"),
    category: str = Form("", description="分类"),
    tags: str = Form("[]", description="标签 JSON"),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """上传文档 — 支持批量，异步处理"""
    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请选择文件")

    results = []
    errors = []

    for file in files:
        # 文件验证
        ext = os.path.splitext(file.filename or "")[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            errors.append({"filename": file.filename, "error": f"不支持的文件类型: {ext}"})
            continue

        if file.size and file.size > settings.max_upload_size:
            errors.append({"filename": file.filename, "error": "文件超过 20MB 限制"})
            continue

        # 保存文件
        file_id = str(uuid.uuid4())
        save_dir = os.path.join(settings.upload_dir, file_id[:2])
        os.makedirs(save_dir, exist_ok=True)
        save_path = os.path.join(save_dir, f"{file_id}_{file.filename}")

        content = await file.read()
        with open(save_path, "wb") as f:
            f.write(content)

        # 计算 SHA256
        file_hash = hashlib.sha256(content).hexdigest()

        # 检查重复
        dup_result = await db.execute(
            select(KBDocument).where(KBDocument.file_hash == file_hash)
        )
        if dup_result.scalar_one_or_none():
            os.remove(save_path)
            errors.append({"filename": file.filename, "error": "文件已存在 (SHA256 重复)"})
            continue

        # 创建数据库记录
        doc = KBDocument(
            id=file_id,
            title=os.path.splitext(file.filename)[0],
            file_name=file.filename,
            file_type=ext.lstrip("."),
            file_size=len(content),
            file_path=save_path,
            file_hash=file_hash,
            status="pending",
            category=category,
            tags=tags,
            uploaded_by=admin.id,
        )
        db.add(doc)
        # 先提交事务，让入库服务能看到新文档
        await db.commit()
        # 同步处理文档入库
        await ingest_document(file_id)
        # 重新加载文档获取最新状态
        result = await db.execute(select(KBDocument).where(KBDocument.id == file_id))
        doc = result.scalar_one()
        results.append(_doc_to_response(doc))

    return {
        "documents": results,
        "errors": errors,
        "message": f"成功上传 {len(results)} 个文件" + (f"，{len(errors)} 个失败" if errors else ""),
    }


@router.get("/documents", response_model=DocumentListResponse)
async def list_documents(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    status_filter: str = Query("", alias="status"),
    category: str = Query(""),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """文档列表 — 分页 + 筛选"""
    query = select(KBDocument)
    count_query = select(func.count(KBDocument.id))

    if status_filter:
        query = query.where(KBDocument.status == status_filter)
        count_query = count_query.where(KBDocument.status == status_filter)
    if category:
        query = query.where(KBDocument.category == category)
        count_query = count_query.where(KBDocument.category == category)

    # 总数
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    # 分页
    offset = (page - 1) * size
    query = query.order_by(KBDocument.created_at.desc()).offset(offset).limit(size)
    result = await db.execute(query)
    docs = result.scalars().all()

    return DocumentListResponse(
        items=[_doc_to_response(d) for d in docs],
        total=total,
        page=page,
        size=size,
    )


@router.get("/documents/{doc_id}")
async def get_document(
    doc_id: str,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """获取文档详情"""
    result = await db.execute(select(KBDocument).where(KBDocument.id == doc_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文档不存在")
    return _doc_to_response(doc)


@router.delete("/documents/{doc_id}")
async def delete_document(
    doc_id: str,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """删除文档及其向量数据"""
    result = await db.execute(select(KBDocument).where(KBDocument.id == doc_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文档不存在")

    # 删除物理文件
    if os.path.exists(doc.file_path):
        os.remove(doc.file_path)

    # 数据库级联删除 (chunks 也会被删除)
    await db.delete(doc)

    # TODO: 从 ChromaDB 删除向量 + 重建 BM25 索引

    return {"message": "文档已删除"}


@router.get("/stats", response_model=KBStatsResponse)
async def get_stats(
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """知识库统计"""
    total_docs_result = await db.execute(select(func.count(KBDocument.id)))
    total_docs = total_docs_result.scalar() or 0

    total_chunks_result = await db.execute(select(func.count(KBChunk.id)))
    total_chunks = total_chunks_result.scalar() or 0

    total_chars_result = await db.execute(select(func.sum(KBChunk.char_count)))
    total_chars = total_chars_result.scalar() or 0

    # 按状态统计
    status_result = await db.execute(
        select(KBDocument.status, func.count(KBDocument.id)).group_by(KBDocument.status)
    )
    by_status = {row[0]: row[1] for row in status_result}

    return KBStatsResponse(
        total_docs=total_docs,
        total_chunks=total_chunks,
        total_chars=total_chars or 0,
        by_status=by_status,
        by_category={},
        total_vectors=total_chunks,
    )


@router.get("/remote-overview", response_model=RemoteKBOverviewResponse)
async def remote_overview(admin: User = Depends(require_admin)):
    """只读汇总共享 Chroma 集合中的资料和向量。"""

    def read_collection():
        store = vector_store.get_vector_store()
        rows = store.collection.get(include=["metadatas"])
        return store.count(), rows

    try:
        total_vectors, rows = await asyncio.wait_for(
            asyncio.to_thread(read_collection), timeout=12
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="远端 Chroma 暂时不可用，请稍后重试",
        ) from exc

    ids = rows["ids"]
    metadatas = rows.get("metadatas") or []
    sources: dict[str, RemoteDocumentResponse] = {}
    for index, chunk_id in enumerate(ids):
        metadata = metadatas[index] if index < len(metadatas) else None
        metadata = metadata or {}
        source_file = str(
            metadata.get("source_file")
            or metadata.get("filename")
            or metadata.get("source")
            or ""
        )
        doc_id = str(metadata.get("doc_id") or source_file or chunk_id)
        name = PurePosixPath(source_file).name if source_file else doc_id
        title = str(metadata.get("title") or PurePosixPath(name).stem)
        source_type = str(
            metadata.get("source_type")
            or PurePosixPath(name).suffix.lstrip(".")
            or "未知"
        )
        if doc_id not in sources:
            sources[doc_id] = RemoteDocumentResponse(
                id=doc_id,
                title=title,
                source_file=source_file or name,
                source_type=source_type,
                chunk_count=0,
            )
        sources[doc_id].chunk_count += 1

    return RemoteKBOverviewResponse(
        collection=get_rag_settings().chroma_collection,
        total_docs=len(sources),
        total_chunks=len(ids),
        total_vectors=total_vectors,
        items=sorted(sources.values(), key=lambda item: item.title),
    )
