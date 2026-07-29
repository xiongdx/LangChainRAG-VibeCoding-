"""认证相关 Pydantic Schemas"""

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64, description="用户名")
    password: str = Field(..., min_length=6, max_length=128, description="密码")
    email: str | None = Field(None, max_length=256, description="邮箱")
    display_name: str | None = Field(None, max_length=128, description="显示名称")


class LoginRequest(BaseModel):
    username: str = Field(..., description="用户名")
    password: str = Field(..., description="密码")


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(..., description="旧密码")
    new_password: str = Field(..., min_length=6, max_length=128, description="新密码")


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: "UserResponse"


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., description="Refresh Token")


class UserResponse(BaseModel):
    id: str
    username: str
    email: str | None
    display_name: str | None
    role: str
    is_active: bool
    created_at: str | None = None


class MessageResponse(BaseModel):
    message: str
