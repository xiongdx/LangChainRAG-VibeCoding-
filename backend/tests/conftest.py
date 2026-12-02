"""pytest 全局 fixture — 测试数据库、测试客户端"""

import os
import sys
import pytest
from httpx import ASGITransport, AsyncClient

# 确保 backend 在 path 中
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# 强制使用内存数据库（不污染真实数据）
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-unit-tests-only"
os.environ["LLM_API_KEY"] = "test-api-key"
os.environ["LLM_BASE_URL"] = "http://test-llm.invalid/v1"
os.environ["LLM_MODEL"] = "test-model"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client():
    """创建测试用的 FastAPI AsyncClient"""
    from app.main import app
    from app.core.database import init_db

    # 初始化内存数据库
    await init_db()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac


@pytest.fixture
async def admin_token(client):
    """注册管理员并返回 (token, username) 元组"""
    import uuid
    name = f"admin_{uuid.uuid4().hex[:8]}"
    resp = await client.post("/api/v1/auth/register", json={
        "username": name,
        "password": "test123456",
    })
    assert resp.status_code == 201
    data = resp.json()
    # Note: 在共享数据库中可能不是第一个用户，role 不一定是 admin
    return data["access_token"], name


@pytest.fixture
async def user_token(client):
    """注册普通用户并返回 (token, username) 元组"""
    import uuid
    # 注册第一个用户（自动 admin），再注册第二个（自动 user）
    a_name = f"au_{uuid.uuid4().hex[:8]}"
    await client.post("/api/v1/auth/register", json={
        "username": a_name, "password": "test123456",
    })
    u_name = f"user_{uuid.uuid4().hex[:8]}"
    resp = await client.post("/api/v1/auth/register", json={
        "username": u_name, "password": "test123456",
    })
    assert resp.status_code == 201
    return resp.json()["access_token"], u_name


@pytest.fixture
def sample_md_file(tmp_path):
    """创建示例 Markdown 文件"""
    content = """# 测试商品 FAQ

## 退货政策
支持7天无理由退货。退货商品需保持原包装完整。

## 退款时间
退款将在1-3个工作日内返还至原支付账户。

## 客服联系
在线客服时间：工作日 9:00-18:00。"""
    file_path = tmp_path / "test_faq.md"
    file_path.write_text(content, encoding="utf-8")
    return str(file_path)
