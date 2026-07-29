---
name: run-app
description: 启动 RAG 知识库问答系统。当用户说"启动应用"、"运行系统"、"启动项目"、"跑起来"、"start the app"、"/run-app"时使用此技能。
user-invocable: true
---

# 启动 RAG 知识库问答系统

## 前置条件

- 项目已通过 `venv/Scripts/pip install -r requirements.txt` 安装后端依赖
- 前端已通过 `npm install` 安装依赖
- 当前工作目录为项目根目录

## 启动方式

### 方式一：一键启动（推荐）

```bash
cmd //c "d:\projects\VibeCoding\LangChainRAG项目\start.bat"
```

这会同时启动：
- 后端 FastAPI 服务（端口 8000）
- 前端 Vite 开发服务器（端口 5173）

### 方式二：分别启动

**启动后端：**
```bash
cd "d:/projects/VibeCoding/LangChainRAG项目"
PYTHONPATH=backend ./venv/Scripts/python -X utf8 -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

**启动前端（新终端）：**
```bash
cd "d:/projects/VibeCoding/LangChainRAG项目/frontend"
npx vite --host 0.0.0.0 --port 5173
```

## 启动后效果

- 后端 API 文档：http://localhost:8000/docs
- 前端页面：http://localhost:5173
- 健康检查：http://localhost:8000/health
- 默认管理员：admin / 123456
- 演示账号：demo / demo123

## 常见问题

### 后端启动失败
- 检查 `.env` 文件中的 API Key 是否正确
- 检查 `venv/` 是否存在（需要先 `python -m venv venv`）
- 检查端口 8000 是否被占用：`tasklist | findstr python`

### 前端启动失败
- 确认 `frontend/node_modules/` 存在（需要先 `npm install`）
- 检查端口 5173 是否被占用

### Embedding 模型
- 首次启动会下载 bge-base-zh-v1.5 模型（~400MB），需要等待
- 如果 GPU 内存不足，可在 `.env` 中设置 `EMBEDDING_DEVICE=cpu`

## 注意事项

- 这是**开发模式**启动，后端支持热重载
- 关闭终端窗口即可停止服务
- 数据持久化在 `data/` 目录（SQLite + ChromaDB + 上传文件）
