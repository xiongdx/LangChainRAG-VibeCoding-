"""种子脚本 — 初始化管理员账户和示例数据"""

import asyncio
import sys
import os

# 确保项目根目录在 python path 中
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.core.database import async_session_factory, init_db, Base, engine
from app.core.security import hash_password
from app.models.user import User
from app.models.kb_document import KBDocument
from app.models.kb_chunk import KBChunk
from sqlalchemy import select


async def seed():
    print("[1/3] Initializing database tables...")
    await init_db()
    print("[2/3] Database tables created.")

    async with async_session_factory() as session:
        # 检查是否已有管理员
        result = await session.execute(select(User).where(User.username == "admin"))
        if result.scalar_one_or_none():
            print("[info] Admin account already exists, skipping.")
        else:
            admin = User(
                username="admin",
                email="admin@example.com",
                display_name="系统管理员",
                hashed_password=hash_password("123456"),
                role="admin",
                is_active=True,
            )
            session.add(admin)
            print("[OK] Admin account created: admin / 123456")

        # 创建示例普通用户
        result = await session.execute(select(User).where(User.username == "demo"))
        if result.scalar_one_or_none():
            print("[info] Demo account already exists, skipping.")
        else:
            demo = User(
                username="demo",
                email="demo@example.com",
                display_name="演示用户",
                hashed_password=hash_password("demo123"),
                role="user",
                is_active=True,
            )
            session.add(demo)
            print("[OK] Demo account created: demo / demo123")

        await session.commit()

    print("[3/3] Seed completed successfully!")


if __name__ == "__main__":
    asyncio.run(seed())
