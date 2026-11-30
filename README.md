# 🏪 RAG 企业级电商知识库问答系统

> **毕业设计项目** | 基于 LangChain + 阿里云百炼的电商知识库 RAG 问答系统

基于 RAG（检索增强生成）架构的企业级知识库问答系统，面向电商场景，支持知识库管理、多用户多会话、流式 AI 问答、引用来源追踪。用户可通过浏览器管理知识库并提问，系统基于知识库内容生成回答并标注引用来源。

---

## ✨ 核心功能

| 模块 | 功能 |
|------|------|
| 🔐 **用户认证** | 注册/登录/JWT 鉴权/密码修改，admin 管理员 + user 普通用户双角色 |
| 📚 **知识库管理** | 文档上传（PDF/DOCX/TXT/MD/CSV）、智能分块、向量化入库、检索测试（仅管理员） |
| 💬 **智能问答** | RAG 流式问答、SSE 实时打字效果、多轮对话、引用来源标注、多会话管理 |
| 📊 **管理后台** | 系统统计、用户管理、审计日志（仅管理员） |
| ⚡ **性能优化** | 混合检索（向量 + BM25 + RRF 融合）、LLM 流式输出、查询改写、Redis 缓存 |

---

## 🏗️ 技术架构

```
┌──────────────────────────────────────────────────┐
│              浏览器 (React 19 + Ant Design 6)      │
│  登录/注册 │ 知识库管理 │ 问答主页 │ 管理后台       │
└─────────────────────┬────────────────────────────┘
                      │ REST + SSE (流式)
┌─────────────────────▼────────────────────────────┐
│              FastAPI 后端 (Python 3.10)            │
│  Auth │ KB API │ Chat API(SSE) │ Admin API        │
└─────────────────────┬────────────────────────────┘
                      │
┌─────────────────────▼────────────────────────────┐
│            RAG 核心引擎 (LangChain 1.x)            │
│  文档加载 → 中文分块 → 向量化 → 混合检索 → 生成   │
└─────────────────────┬────────────────────────────┘
                      │
┌─────────────────────▼────────────────────────────┐
│              数据层                                 │
│  SQLite (用户/会话) │ ChromaDB (向量) │ Redis (缓存) │
└──────────────────────────────────────────────────┘
```

### 技术栈

| 层级 | 技术 | 版本 |
|------|------|------|
| **LLM** | 阿里云百炼 Qwen-Plus | — |
| **Embedding** | BGE (bge-base-zh-v1.5) 本地 GPU | — |
| **后端框架** | FastAPI + Uvicorn | 0.115+ / 0.30+ |
| **AI 框架** | LangChain + LangChain Community | 0.3+ |
| **向量数据库** | ChromaDB | 0.5+ |
| **关系数据库** | SQLite + SQLAlchemy 2.0 (async) | — |
| **缓存** | Redis (可选) | 5.0+ |
| **前端框架** | React + TypeScript | 19.2 / 6.0 |
| **UI 库** | Ant Design + @ant-design/icons | 6.5 / 6.3 |
| **状态管理** | Zustand | 5.0 |
| **构建工具** | Vite | 5.4 |
| **测试** | pytest + pytest-asyncio | 8.0+ |

### RAG 流水线

```
用户问题
  ↓ 查询改写（LLM 生成 2-3 个变体）
  ↓ 混合检索（向量语义 + BM25 关键词 → RRF 融合）
  ↓ 重排序（Cross-Encoder 二次打分）
  ↓ 上下文组装（拼接知识库片段 + 历史对话）
  ↓ LLM 流式生成（Qwen-Plus → SSE 逐 token 推送）
  ↓ 引用标注（回答中的 [N] 映射到知识库来源）
```

---

## 🚀 快速开始

### 环境要求

| 组件 | 最低版本 | 说明 |
|------|---------|------|
| Python | 3.10+ | 推荐 3.10 |
| Node.js | 18+ | |
| CUDA (可选) | 11.8+ | GPU 加速 Embedding，需要 NVIDIA 显卡 |
| Redis (可选) | 7.x | 问答缓存和限流 |

### 安装与启动

#### 1. 克隆项目

```bash
git clone <repo-url>
cd LangChainRAG项目
```

#### 2. 配置环境变量

编辑 `.env` 文件，填入你的阿里云百炼 API Key：

```bash
LLM_API_KEY=你的百炼API密钥
```

> 其他配置（数据库、Redis、JWT 等）已有默认值，可按需修改。

#### 3. 安装后端依赖

```bash
python -m venv venv
venv\Scripts\pip install -r backend\requirements.txt
```

#### 4. 初始化数据库

```bash
set PYTHONPATH=backend
venv\Scripts\python -X utf8 backend\scripts\seed.py
```

#### 5. 安装前端依赖

```bash
cd frontend
npm install
cd ..
```

#### 6. 启动系统

**一键启动（推荐）：**

```bash
start.bat
```

**或分别启动：**

```bash
# 终端 1 — 后端
set PYTHONPATH=backend
venv\Scripts\python -X utf8 -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# 终端 2 — 前端
cd frontend
npx vite --host 0.0.0.0 --port 5173
```

### 访问系统

| 地址 | 说明 |
|------|------|
| http://localhost:5173 | 前端页面 |
| http://localhost:8000/docs | Swagger API 文档 |
| http://localhost:8000/health | 健康检查 |

### 默认账号

| 用户名 | 密码 | 角色 |
|--------|------|------|
| `admin` | `123456` | 管理员（可访问知识库管理 + 管理后台） |
| `demo` | `demo123` | 普通用户（仅问答） |

---

## 📖 使用指南

### 知识库管理（管理员）

1. 使用 `admin` 账号登录
2. 点击 **管理后台 → 知识库管理**
3. 上传文档（支持 PDF、DOCX、TXT、MD、CSV，单文件最大 20MB）
4. 文档自动分块、向量化，状态变为"就绪"后可被检索

### 智能问答（所有用户）

1. 点击 **新建对话** 创建会话
2. 输入问题，按 Enter 发送
3. AI 基于知识库内容流式回答，并标注引用来源
4. 点击引用标签可查看原文片段
5. 左侧可切换/删除历史会话

---

## 研究生办事语料

小组成员 E 的语料交付位于 [corpus](corpus/README.md)，包含 8 份原始资料、195 个带来源定位的片段、32 道供成员 F 复核的候选评测题，以及构建和校验脚本。检索输入为 `corpus/chunks.jsonl`，引用字段与接入方式见该目录说明。

在该目录安装依赖后，可以重建并校验语料。

```bash
cd corpus
pip install -r requirements.txt
python scripts/build.py
python scripts/validate.py
```

构建还需要系统提供 `pdftotext`，Ubuntu 可通过 `poppler-utils` 安装。语料 JSONL 的接入方式由检索模块按交接说明实现，当前 Web 上传入口支持的格式见上文使用指南。

## 📁 项目结构

```
LangChainRAG项目/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI 入口 + 生命周期
│   │   ├── config.py                # 配置管理 (pydantic-settings)
│   │   ├── dependencies.py          # 依赖注入 (get_db, get_current_user)
│   │   ├── api/v1/
│   │   │   ├── auth.py              # 认证 API (注册/登录/Token)
│   │   │   ├── kb.py                # 知识库管理 API
│   │   │   ├── chat.py              # 问答 API (SSE 流式)
│   │   │   └── admin.py             # 管理后台 API
│   │   ├── models/                  # SQLAlchemy 数据模型
│   │   ├── schemas/                 # Pydantic 请求/响应模型
│   │   ├── services/
│   │   │   └── kb_ingestion_service.py  # 文档入库流水线
│   │   ├── rag/                     # RAG 核心引擎
│   │   │   ├── document_loader.py   # 多格式文档解析
│   │   │   ├── text_splitter.py     # 中文智能分块
│   │   │   ├── embedding_service.py # 本地 BGE 向量化 (GPU)
│   │   │   ├── vector_store.py      # ChromaDB 向量存储
│   │   │   ├── bm25_index.py        # BM25 关键词索引 (jieba)
│   │   │   ├── hybrid_retriever.py  # 混合检索 + RRF 融合
│   │   │   ├── query_rewriter.py    # LLM 查询改写
│   │   │   ├── reranker.py          # Cross-Encoder 重排序
│   │   │   ├── context_assembler.py # 上下文组装 + 引用
│   │   │   └── rag_chain.py         # RAG 链编排 (核心)
│   │   └── core/
│   │       ├── database.py           # SQLAlchemy 异步引擎
│   │       ├── redis_client.py       # Redis 连接池
│   │       ├── security.py           # JWT + bcrypt
│   │       └── middleware.py         # 限流/追踪/计时中间件
│   ├── tests/                        # pytest 单元测试 (35 个)
│   ├── scripts/seed.py               # 数据库初始化脚本
│   ├── requirements.txt
│   └── pytest.ini
├── frontend/
│   ├── src/
│   │   ├── api/                      # Axios + API 函数
│   │   ├── stores/                   # Zustand 状态 (auth, chat)
│   │   ├── components/
│   │   │   ├── auth/                 # 登录/注册/路由守卫
│   │   │   ├── chat/                 # 问答主页 (流式+引用)
│   │   │   ├── kb/                   # 知识库管理页
│   │   │   ├── admin/                # 管理后台/统计
│   │   │   ├── profile/              # 个人中心
│   │   │   └── layout/               # 主布局
│   │   └── types/                    # TypeScript 类型
│   ├── package.json
│   └── vite.config.ts
├── data/                             # 持久化数据 (自动生成)
├── .claude/                          # Claude Code 配置
│   ├── skills/                       # 技能 (run-app/unit-test/...)
│   ├── agents/                       # 智能体 (tester/quality/...)
│   └── hooks/                        # Git hooks
├── .env                              # 环境变量 (需自行配置)
├── .env.example                      # 环境变量模板
├── start.bat                         # 一键启动脚本
└── README.md
```

---

## 🧪 测试

```bash
cd backend
PYTHONPATH=. python -m pytest tests/ -v --tb=short
```

> 当前 **35 个测试全部通过**，覆盖认证服务和 RAG 流水线。

---

## 🔧 Claude Code 集成

本项目配备了完整的 Claude Code 基础设施：

| 类型 | 名称 | 说明 |
|------|------|------|
| Skill | `/run-app` | 一键启动系统 |
| Skill | `/rebuild-app` | 重建依赖和环境 |
| Skill | `/unit-test` | 编写和执行单元测试 |
| Skill | `/comments-check` | 注释覆盖率和准确性检查 |
| Skill | `/security-audit` | 安全审查（敏感信息/注入/配置） |
| Agent | `tester` | 自动化测试专家 |
| Agent | `quality-engineer` | 代码质量审查（安全+注释+健康） |
| Agent | `gitcommit-agent` | Git 提交门禁（测试+质检→提交） |

---

## ⚠️ 注意事项

- **Embedding 模型**：首次启动会自动下载 bge-base-zh-v1.5（~400MB），需等待
- **GPU 内存**：T600 4GB 可正常运行，如显存不足可在 `.env` 中设置 `EMBEDDING_DEVICE=cpu`
- **Redis**：不启动 Redis 系统也可正常运行（缓存功能自动禁用），详见启动日志
- **API 配额**：LLM 调用消耗阿里云百炼配额，注意控制测试频率
- **生产部署**：建议将 SQLite 替换为 PostgreSQL，并启用 Redis 缓存

---

## 📄 License

MIT — 本项目为毕业设计作品，仅供学习和研究使用。
