"""认证模块单元测试"""

import pytest
from httpx import AsyncClient


class TestAuthService:
    """密码哈希 + JWT Token 单元测试"""

    def test_hash_password(self):
        from app.core.security import hash_password
        result = hash_password("mysecret")
        assert result.startswith("$2b$")
        assert len(result) > 50

    def test_verify_password_correct(self):
        from app.core.security import hash_password, verify_password
        hashed = hash_password("mysecret")
        assert verify_password("mysecret", hashed) is True

    def test_verify_password_wrong(self):
        from app.core.security import hash_password, verify_password
        hashed = hash_password("mysecret")
        assert verify_password("wrong", hashed) is False

    def test_create_access_token(self):
        from app.core.security import create_access_token
        token, expires = create_access_token("user-123", "admin")
        assert "." in token  # JWT has 3 parts
        assert expires is not None

    def test_decode_token_valid(self):
        from app.core.security import create_access_token, decode_token
        token, _ = create_access_token("user-456", "user")
        payload = decode_token(token)
        assert payload["sub"] == "user-456"
        assert payload["role"] == "user"
        assert payload["type"] == "access"

    def test_decode_token_invalid(self):
        from app.core.security import decode_token
        assert decode_token("not.a.valid.token") is None
        assert decode_token("") is None

    def test_create_refresh_token(self):
        from app.core.security import create_refresh_token, decode_token
        token, _ = create_refresh_token("user-789")
        payload = decode_token(token)
        assert payload["sub"] == "user-789"
        assert payload["type"] == "refresh"


class TestRegisterAPI:
    """用户注册 API 测试"""

    @pytest.mark.asyncio
    async def test_register_success(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/register", json={
            "username": "newuser",
            "password": "pass123456",
            "email": "new@test.com",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert "access_token" in data
        assert data["user"]["username"] == "newuser"
        assert data["user"]["role"] == "admin"  # 第一个用户自动成为 admin

    @pytest.mark.asyncio
    async def test_register_duplicate_username(self, client: AsyncClient):
        await client.post("/api/v1/auth/register", json={
            "username": "dupuser",
            "password": "pass123456",
        })
        resp = await client.post("/api/v1/auth/register", json={
            "username": "dupuser",
            "password": "pass123456",
        })
        assert resp.status_code == 409  # 用户名已存在

    @pytest.mark.asyncio
    async def test_register_short_password(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/register", json={
            "username": "shortpw",
            "password": "12345",  # 少于6位
        })
        assert resp.status_code == 422  # Pydantic 校验失败

    @pytest.mark.asyncio
    async def test_register_short_username(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/register", json={
            "username": "a",  # 少于2位
            "password": "pass123456",
        })
        assert resp.status_code == 422


class TestLoginAPI:
    """登录 API 测试"""

    @pytest.mark.asyncio
    async def test_login_success(self, client: AsyncClient, admin_token):
        token, username = admin_token
        resp = await client.post("/api/v1/auth/login", json={
            "username": username,
            "password": "test123456",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["token_type"] == "bearer"
        assert data["user"]["username"] == username

    @pytest.mark.asyncio
    async def test_login_wrong_password(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/login", json={
            "username": "testadmin",
            "password": "wrongpassword",
        })
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_login_nonexistent_user(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/login", json={
            "username": "nobody",
            "password": "whatever",
        })
        assert resp.status_code == 401


class TestChangePasswordAPI:
    """修改密码 API 测试"""

    @pytest.mark.asyncio
    async def test_change_password_success(self, client: AsyncClient, user_token):
        token, username = user_token
        resp = await client.post(
            "/api/v1/auth/change-password",
            json={"old_password": "test123456", "new_password": "newpass789"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["message"] == "密码修改成功"

        # 用新密码登录
        resp2 = await client.post("/api/v1/auth/login", json={
            "username": username,
            "password": "newpass789",
        })
        assert resp2.status_code == 200

    @pytest.mark.asyncio
    async def test_change_password_wrong_old(self, client: AsyncClient, user_token):
        token, _ = user_token
        resp = await client.post(
            "/api/v1/auth/change-password",
            json={"old_password": "wrongold", "new_password": "newpass789"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_change_password_no_token(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/auth/change-password",
            json={"old_password": "test123456", "new_password": "newpass789"},
        )
        assert resp.status_code == 401


class TestMeAPI:
    """获取当前用户 API 测试"""

    @pytest.mark.asyncio
    async def test_get_me(self, client: AsyncClient, admin_token):
        token, _ = admin_token
        resp = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["role"] in ("admin", "user")  # fixture 共享，角色不定
        assert "username" in data

    @pytest.mark.asyncio
    async def test_get_me_no_token(self, client: AsyncClient):
        resp = await client.get("/api/v1/auth/me")
        assert resp.status_code == 401
