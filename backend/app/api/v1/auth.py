"""认证 API — 注册、登录、Token 刷新、修改密码"""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.core.security import hash_password, verify_password, create_access_token, create_refresh_token, decode_token
from app.core.redis_client import get_redis
from app.models.user import User
from app.schemas.auth import (
    RegisterRequest, LoginRequest, ChangePasswordRequest,
    TokenResponse, RefreshRequest, UserResponse, MessageResponse,
)
from app.dependencies import get_current_user

router = APIRouter()


def _user_to_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at.isoformat() if user.created_at else None,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(req: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """用户注册 — 注册成功后自动登录"""
    # 检查用户名是否已存在
    existing = await db.execute(select(User).where(User.username == req.username))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="用户名已存在")

    # 第一个注册用户自动成为管理员
    count_result = await db.execute(select(User))
    is_first = count_result.first() is None

    user = User(
        username=req.username,
        email=req.email,
        display_name=req.display_name or req.username,
        hashed_password=hash_password(req.password),
        role="admin" if is_first else "user",
    )
    db.add(user)
    await db.flush()

    # 生成 Token
    access_token, access_exp = create_access_token(user.id, user.role)
    refresh_token, refresh_exp = create_refresh_token(user.id)

    # 存储 Refresh Token 到 Redis
    try:
        redis = await get_redis()
        await redis.setex(
            f"refresh_token:{user.id}",
            60 * 60 * 24 * 7,  # 7 days
            refresh_token,
        )
    except Exception:
        pass

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=1800,
        user=_user_to_response(user),
    )


@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """用户登录"""
    result = await db.execute(select(User).where(User.username == req.username))
    user = result.scalar_one_or_none()

    if not user or not verify_password(req.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="用户已被禁用")

    # 更新最后登录时间
    user.last_login_at = datetime.now(timezone.utc)

    # 生成 Token
    access_token, access_exp = create_access_token(user.id, user.role)
    refresh_token, refresh_exp = create_refresh_token(user.id)

    # 存储 Refresh Token
    try:
        redis = await get_redis()
        await redis.setex(f"refresh_token:{user.id}", 60 * 60 * 24 * 7, refresh_token)
    except Exception:
        pass

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=1800,
        user=_user_to_response(user),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(req: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """刷新 Access Token"""
    payload = decode_token(req.refresh_token)
    if payload is None or payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh Token 无效或已过期")

    user_id = payload.get("sub")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不存在或已禁用")

    # 验证 Redis 中的 Refresh Token
    try:
        redis = await get_redis()
        stored = await redis.get(f"refresh_token:{user_id}")
        if stored != req.refresh_token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh Token 已失效")
    except HTTPException:
        raise
    except Exception:
        pass

    # 生成新 Token
    access_token, _ = create_access_token(user.id, user.role)
    new_refresh_token, _ = create_refresh_token(user.id)

    # 更新 Redis
    try:
        redis = await get_redis()
        await redis.setex(f"refresh_token:{user.id}", 60 * 60 * 24 * 7, new_refresh_token)
    except Exception:
        pass

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=1800,
        user=_user_to_response(user),
    )


@router.post("/change-password", response_model=MessageResponse)
async def change_password(
    req: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """修改密码"""
    if not verify_password(req.old_password, current_user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="旧密码错误")

    current_user.hashed_password = hash_password(req.new_password)

    # 使所有 Refresh Token 失效
    try:
        redis = await get_redis()
        await redis.delete(f"refresh_token:{current_user.id}")
    except Exception:
        pass

    return MessageResponse(message="密码修改成功")


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """获取当前用户信息"""
    return _user_to_response(current_user)
