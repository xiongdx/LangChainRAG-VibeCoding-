"""中间件 — 限流、审计日志、请求 ID"""

import time
import uuid
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from app.core.redis_client import get_redis


class RateLimitMiddleware(BaseHTTPMiddleware):
    """基于 Redis 的滑动窗口限流中间件"""

    def __init__(self, app, requests_per_minute: int = 60, exempt_paths: list = None):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.exempt_paths = exempt_paths or ["/health", "/docs", "/openapi.json", "/api/v1/auth/login", "/api/v1/auth/register"]

    async def dispatch(self, request: Request, call_next):
        # 跳过白名单路径
        if any(request.url.path.startswith(p) for p in self.exempt_paths):
            return await call_next(request)

        # 获取客户端标识 (优先用 user-id header，否则用 IP)
        client_id = request.headers.get("x-user-id", request.client.host)
        key = f"rate_limit:{client_id}"

        try:
            redis = await get_redis()
            if redis is None:
                return await call_next(request)

            current = await redis.get(key)
            if current and int(current) >= self.requests_per_minute:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "请求过于频繁，请稍后再试"},
                )

            pipe = redis.pipeline()
            pipe.incr(key)
            pipe.expire(key, 60)
            await pipe.execute()

        except Exception:
            pass

        return await call_next(request)


class RequestIDMiddleware(BaseHTTPMiddleware):
    """为每个请求添加唯一 ID"""

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["x-request-id"] = request_id
        return response


class TimingMiddleware(BaseHTTPMiddleware):
    """记录请求耗时"""

    async def dispatch(self, request: Request, call_next):
        start = time.time()
        response = await call_next(request)
        elapsed = time.time() - start
        response.headers["x-process-time"] = f"{elapsed:.4f}"
        return response
