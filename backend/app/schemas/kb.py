"""知识库相关 Pydantic Schemas"""

from pydantic import BaseModel, Field


class DocumentResponse(BaseModel):
    id: str
    title: str
    file_name: str
    file_type: str
    file_size: int
    status: str
    chunk_count: int
    char_count: int
    category: str | None
    tags: str
    created_at: str | None = None


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int
    page: int
    size: int


class KBStatsResponse(BaseModel):
    total_docs: int
    total_chunks: int
    total_chars: int
    by_status: dict
    by_category: dict
    total_vectors: int


class RemoteDocumentResponse(BaseModel):
    id: str
    title: str
    source_file: str
    source_type: str
    chunk_count: int


class RemoteKBOverviewResponse(BaseModel):
    collection: str
    total_docs: int
    total_chunks: int
    total_vectors: int
    items: list[RemoteDocumentResponse]


class SearchTestRequest(BaseModel):
    query: str = Field(..., description="测试查询文本")
    top_k: int = Field(5, ge=1, le=20, description="返回结果数")


class ChunkResult(BaseModel):
    chunk_id: str
    doc_title: str
    content: str
    score: float
    metadata: dict


class SearchTestResponse(BaseModel):
    query: str
    results: list[ChunkResult]
