"""知识库文档入库服务 — 完整的文档处理流水线"""

import uuid
from sqlalchemy import select
from app.core.database import async_session_factory
from app.rag.document_loader import load_document
from app.rag.text_splitter import split_documents
from app.rag.embedding_service import embed_texts
from app.rag.vector_store import get_vector_store
from app.rag.bm25_index import get_bm25_index
from app.models.kb_document import KBDocument
from app.models.kb_chunk import KBChunk


async def ingest_document(doc_id: str) -> None:
    """处理单个文档: 加载 → 分块 → 向量化 → 存储"""
    async with async_session_factory() as db:
        # 加载文档记录
        result = await db.execute(select(KBDocument).where(KBDocument.id == doc_id))
        doc = result.scalar_one_or_none()
        if not doc:
            return

        try:
            # 更新状态为处理中
            doc.status = "processing"
            await db.commit()

            # Step 1: 加载文档
            documents = load_document(doc.file_path, doc.file_type)
            if not documents:
                doc.status = "error"
                doc.error_message = "文档无有效内容"
                await db.commit()
                return

            # 注入文档元数据到每个 document
            for d in documents:
                d.metadata["doc_id"] = doc.id
                d.metadata["filename"] = doc.file_name
                d.metadata["category"] = doc.category or ""
                d.metadata["tags"] = doc.tags or "[]"

            # Step 2: 智能分块
            chunks = split_documents(documents)
            if not chunks:
                doc.status = "error"
                doc.error_message = "文档分块失败"
                await db.commit()
                return

            print(f"[Ingestion] {doc.file_name}: {len(chunks)} chunks created")

            # Step 3: 向量化
            texts = [c.page_content for c in chunks]
            embeddings = await embed_texts(texts)

            # Step 4: 存储到 ChromaDB
            chunk_ids = [str(uuid.uuid4()) for _ in chunks]
            metadatas = []
            for i, chunk in enumerate(chunks):
                meta = {
                    "doc_id": doc.id,
                    "filename": doc.file_name,
                    "chunk_index": i,
                    "source": chunk.metadata.get("source", doc.file_name),
                    "category": doc.category or "",
                    "page": chunk.metadata.get("page", ""),
                }
                metadatas.append(meta)

            vector_store = get_vector_store()
            vector_store.add_chunks(
                chunk_ids=chunk_ids,
                embeddings=embeddings,
                documents=texts,
                metadatas=metadatas,
            )

            # Step 5: 存储元数据到 SQLite
            for i, chunk in enumerate(chunks):
                db_chunk = KBChunk(
                    id=chunk_ids[i],
                    document_id=doc.id,
                    chunk_index=i,
                    content=texts[i],
                    char_count=len(texts[i]),
                    vector_id=chunk_ids[i],
                    metadata_json=str({
                        "page": chunk.metadata.get("page", ""),
                        "source": chunk.metadata.get("source", doc.file_name),
                    }),
                )
                db.add(db_chunk)

            # Step 6: 更新 BM25 索引
            bm25_chunks = [{
                "chunk_id": chunk_ids[i],
                "content": texts[i],
                "metadata": metadatas[i],
            } for i in range(len(chunks))]
            get_bm25_index().add_chunks(bm25_chunks)

            # Step 7: 更新文档状态
            doc.status = "ready"
            doc.chunk_count = len(chunks)
            doc.char_count = sum(len(t) for t in texts)
            await db.commit()

            print(f"[Ingestion] {doc.file_name}: completed ({len(chunks)} chunks)")

        except Exception as e:
            doc.status = "error"
            doc.error_message = str(e)
            await db.commit()
            print(f"[Ingestion] {doc.file_name}: failed - {e}")
