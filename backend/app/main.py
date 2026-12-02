"""FastAPI 应用入口"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.core.database import init_db, close_db
from app.core.redis_client import close_redis
from app.core.middleware import RequestIDMiddleware, TimingMiddleware, RateLimitMiddleware

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    await init_db()
    print(f"[OK] Database initialized")
    print(f"[LLM] {settings.llm_model} @ {settings.llm_base_url}")
    print(f"[Embedding] {settings.embedding_model}")

    # 检测 Redis（不可用则跳过，不阻塞启动）
    from app.core.redis_client import get_redis
    redis = await get_redis()
    print(f"[Redis] {'Connected' if redis else 'Not available (caching disabled)'}")
    yield
    # 关闭时
    await close_db()
    await close_redis()
    print("[OK] Server shutdown complete")


app = FastAPI(
    title="西电杭州研究院规章问答系统",
    description="基于 LangChain 的研究生规章 RAG 问答系统",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url=None,
)

# ==================== 中间件注册 ====================

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 请求追踪
app.add_middleware(RequestIDMiddleware)
app.add_middleware(TimingMiddleware)

# 限流
app.add_middleware(
    RateLimitMiddleware,
    requests_per_minute=200,
    exempt_paths=["/health", "/health/ready", "/docs", "/openapi.json"],
)


# ==================== 注册路由 ====================

@app.get("/health")
async def health_check():
    return {"status": "ok", "version": "1.0.0"}


@app.get("/health/ready")
async def readiness_check(response: Response):
    """检查 BM25、Chroma、Ollama 和 LLM 配置是否可支持完整问答。"""
    from app.core.readiness import check_readiness

    result = await check_readiness()
    if result["status"] != "ready":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result


# 懒加载路由 — 避免循环导入
def register_routers():
    from app.api.v1.auth import router as auth_router
    from app.api.v1.kb import router as kb_router
    from app.api.v1.chat import router as chat_router
    from app.api.v1.admin import router as admin_router

    app.include_router(auth_router, prefix="/api/v1/auth", tags=["认证"])
    app.include_router(kb_router, prefix="/api/v1/kb", tags=["知识库管理"])
    app.include_router(chat_router, prefix="/api/v1/chat", tags=["问答"])
    app.include_router(admin_router, prefix="/api/v1/admin", tags=["管理后台"])


register_routers()


# ==================== 启动入口 ====================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )
