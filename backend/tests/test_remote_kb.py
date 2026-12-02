"""管理页应显示共享 Chroma 集合，而不是本地上传记录。"""

import pytest


@pytest.mark.asyncio
async def test_remote_overview_groups_chroma_chunks_by_document(client, monkeypatch):
    from app.main import app
    from app.dependencies import require_admin
    from app.rag import vector_store

    class FakeCollection:
        def get(self, *, include):
            assert include == ["metadatas"]
            return {
                "ids": ["a-1", "a-2", "b-1"],
                "metadatas": [
                    {"doc_id": "A", "title": "奖学金办法", "source_file": "raw/a.pdf", "source_type": "pdf"},
                    {"doc_id": "A", "title": "奖学金办法", "source_file": "raw/a.pdf", "source_type": "pdf"},
                    {"doc_id": "B", "title": "学位规定", "source_file": "raw/b.pdf", "source_type": "pdf"},
                ],
            }

    class FakeStore:
        collection = FakeCollection()

        def count(self):
            return 3

    monkeypatch.setattr(vector_store, "get_vector_store", lambda: FakeStore())
    app.dependency_overrides[require_admin] = lambda: object()
    try:
        response = await client.get("/api/v1/kb/remote-overview")
    finally:
        app.dependency_overrides.pop(require_admin, None)

    assert response.status_code == 200
    body = response.json()
    assert body["total_docs"] == 2
    assert body["total_chunks"] == 3
    assert body["total_vectors"] == 3
    assert {item["title"]: item["chunk_count"] for item in body["items"]} == {
        "奖学金办法": 2,
        "学位规定": 1,
    }


@pytest.mark.asyncio
async def test_remote_overview_reports_unavailable_service(client, monkeypatch):
    from app.main import app
    from app.dependencies import require_admin
    from app.rag import vector_store

    def unavailable():
        raise OSError("Chroma is offline")

    monkeypatch.setattr(vector_store, "get_vector_store", unavailable)
    app.dependency_overrides[require_admin] = lambda: object()
    try:
        response = await client.get("/api/v1/kb/remote-overview")
    finally:
        app.dependency_overrides.pop(require_admin, None)

    assert response.status_code == 503
    assert "Chroma" in response.json()["detail"]
