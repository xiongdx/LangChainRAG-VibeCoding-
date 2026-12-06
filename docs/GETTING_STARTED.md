# 从克隆仓库到运行

这份指南面向第一次在自己电脑上运行项目的协作者。建议在 Linux、macOS 或 Windows WSL 中执行命令；以下命令使用 Bash。项目由 FastAPI 后端、React 前端、本机 SQLite，以及队友维护的远端 Chroma 和嵌入服务组成。

## 1. 获取代码与准备工具

需要 Git、Python 3.12 或更新版本、[uv](https://docs.astral.sh/uv/getting-started/installation/)、Node.js 24 和 npm。Node.js 24 是本项目已验证的版本。Windows 用户可在 WSL 的终端中完成以下步骤，并在 Windows 浏览器打开网页。

```bash
git clone https://github.com/xiongdx/LangChainRAG-VibeCoding-.git
cd LangChainRAG-VibeCoding-
```

## 2. 安装依赖并配置后端

在**项目根目录**执行：

```bash
uv sync
cp .env.example .env
```

打开根目录的 `.env`，检查以下配置：

| 配置 | 用途 |
| --- | --- |
| `CHROMA_URL`、`CHROMA_COLLECTION` | 连接队友已有的规章向量库，集合名为 `chunks`。 |
| `EMBEDDING_BASE_URL`、`EMBEDDING_MODEL` | 连接远端 Ollama 嵌入服务，模型为 `bge-m3`。 |
| `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL` | 调用大模型完成证据审查和回答；三项都要填写。 |

`.env.example` 中已写入目前共享的 Chroma 和嵌入服务地址；服务由队友维护，地址或状态变化时向负责的队友确认。已有集合不需要重新建库，也不要为了启动网页运行导入语料的命令。

大模型参数需要使用自己的、与 OpenAI 接口兼容的服务配置。例如使用阿里云百炼时，`LLM_BASE_URL` 填控制台显示的 OpenAI 兼容地址，`LLM_MODEL` 填该服务实际可用的模型名。不要把 API Key 写进代码、聊天截图或 Git 提交。

建议为本机生成独立的 JWT 密钥。运行下面的命令后，把输出复制到 `.env` 的 `JWT_SECRET_KEY=` 后面：

```bash
python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
```

## 3. 启动后端和前端

开两个终端，均先进入项目根目录。终端 A 启动后端：

**Linux命令**
```bash
PYTHONPATH=backend .venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

**Win命令**
```bash
$env:PYTHONPATH = "backend"; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

启动时会自动创建 `data/rag_system.db` 及数据库表。这个 SQLite 只保存**这台电脑**上的网站账号、对话和本机上传记录；它不会从 GitHub 下载，也不是远端 Chroma 向量库。

终端 B 启动前端：

```bash
cd frontend
npm ci
npm run dev -- --host 0.0.0.0 --port 5173
```

浏览器打开 <http://127.0.0.1:5173/>。前端默认请求 <http://127.0.0.1:8000/api/v1>；两个终端都需要保持运行。结束服务时在各自终端按 `Ctrl+C`。

如果 8000 或 5173 被占用，可自行换端口。换后端端口时，把 `frontend/.env.example` 复制为 `frontend/.env.local`，将 `VITE_API_BASE_URL` 改为实际后端地址并重启前端；换前端端口时，还需在根目录 `.env` 的 `CORS_ORIGINS` 中加入该网页的完整来源并重启后端。示例见 [个人 WSL 启动说明](LOCAL_RUN_AND_TEST.md)。

## 4. 检查与试用

1. 打开 <http://127.0.0.1:8000/health>，看到 `"status":"ok"` 表示后端进程已启动。
2. 打开 <http://127.0.0.1:8000/health/ready>。`ready` 表示本地检索、远端 Chroma、嵌入服务和大模型配置均通过检查；`degraded` 会指出未就绪的组件。该检查不等于实际模型请求一定成功。
3. 打开网页注册一个账号，再登录。每台电脑的 SQLite 独立，因此没有随仓库提供的通用用户名和密码；**该数据库中第一个注册的账号会成为管理员**。正常启动不需要运行 `backend/scripts/seed.py`。
4. 在「问答」中试问 `学业奖学金的评审条件是什么？`，检查回答和引用；再问 `学校食堂今天的红烧肉多少钱？`，检查证据不足时是否拒答。
5. 管理员可查看远端知识库概览。远端集合是团队共享的，上传资料会改变共享数据，操作前先与负责知识库的队友协调。

问答会调用外部大模型，可能产生 API 费用。如果暂时没有大模型配置，仍可启动网页并使用注册、登录等本地功能，但完整问答无法工作。

## 5. 常见问题

| 现象 | 检查方法 |
| --- | --- |
| 网页提示 `Failed to fetch` | 确认后端终端仍在运行，前端 API 地址和后端端口一致。 |
| `/health/ready` 返回 503、`degraded` | 查看 `components` 中哪一项的 `ok` 为 `false`；远端 Chroma 或 Ollama 不可用时联系维护服务的队友。 |
| 问答提示 LLM 未配置 | 检查根目录 `.env` 的三项 `LLM_*` 配置，保存后重启后端。 |
| 后端日志出现 `OPTIONS ... 400` | 浏览器地址的协议、主机名和端口必须出现在 `CORS_ORIGINS` 中；`localhost` 与 `127.0.0.1` 是不同来源。 |
| 管理员看到本机文档数为 0 | 新机器的 SQLite 原本就是空的；查看远端知识库概览确认共享语料。 |
| 端口提示 `Address already in use` | 已有服务可能正在运行；先打开对应地址检查，或换端口并同步更新 API 与跨域配置。 |

修改 `.env` 后重启后端；修改 `frontend/.env.local` 后重启前端。API 文档位于 <http://127.0.0.1:8000/docs>。

## 6. 运行自动检查

在项目根目录：

```bash
PYTHONPATH=backend .venv/bin/python -m pytest backend/tests -q
```

在 `frontend` 目录：

```bash
npm run test
npm run lint
npm run build
```

这些检查主要验证代码；实际问答还依赖远端服务和你配置的大模型。
