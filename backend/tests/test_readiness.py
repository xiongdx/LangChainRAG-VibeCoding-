"""服务就绪状态测试，不连接真实远程服务。"""

import pytest


def test_llm_config_requires_non_placeholder_values():
    from app.config import Settings

    assert Settings(
        llm_base_url="",
        llm_api_key="",
        llm_model="",
        _env_file=None,
    ).llm_configured is False
    assert Settings(
        llm_base_url="https://llm.example.com/v1",
        llm_api_key="your-api-key",
        llm_model="your-chat-model",
        _env_file=None,
    ).llm_configured is False
    assert Settings(
        llm_base_url="https://llm.example.com/v1",
        llm_api_key="real-test-key",
        llm_model="qwen-plus",
        _env_file=None,
    ).llm_configured is True


@pytest.mark.asyncio
async def test_readiness_aggregates_component_status(monkeypatch):
    import app.core.readiness as readiness

    async def ok_sparse():
        return {"ok": True, "message": "ok"}

    async def failed_chroma():
        return {"ok": False, "message": "connection refused"}

    async def ok_embedding():
        return {"ok": True, "message": "ok"}

    class FakeSettings:
        llm_configured = True
        llm_base_url = "https://llm.example.com/v1"
        llm_model = "qwen-plus"

    monkeypatch.setattr(readiness, "_check_sparse", ok_sparse)
    monkeypatch.setattr(readiness, "_check_chroma", failed_chroma)
    monkeypatch.setattr(readiness, "_check_embedding", ok_embedding)
    monkeypatch.setattr(readiness, "get_settings", lambda: FakeSettings())

    result = await readiness.check_readiness()

    assert result["status"] == "degraded"
    assert result["components"]["chroma"]["ok"] is False
    assert result["components"]["llm"]["ok"] is True
