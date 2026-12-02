# WSL 本地启动与测试

这份文档适用于本机 Ubuntu-20.04 中的项目：`/home/ghy/projects/LangChainRAG-VibeCoding-`。目前 Python 虚拟环境、Node 依赖和根目录 `.env` 都已经配置好。后端使用 **8001** 端口，前端使用 **5174** 端口，以免和 Windows 中可能运行的 8000/5173 端口冲突。

## 1. 先看服务是否已经运行

在 Windows 浏览器分别打开：

- 前端：<http://127.0.0.1:5174/>
- 后端就绪检查：<http://127.0.0.1:8001/health/ready>

如果前端能打开，并且就绪检查返回 `"status":"ready"`，直接跳到「3. 在页面里测试」。如果打不开，再按下面两步启动。就绪检查中的 LLM 项只检查配置是否完整；能否实际调用模型，要以问答测试为准。

## 2. 启动服务

在 Windows 打开**两个 PowerShell 终端**。每个终端都先输入 `wsl -d Ubuntu-20.04` 进入 Linux。以下命令都在 WSL 终端里执行，不要在 Windows 项目副本里执行。

### 终端 A：后端

```bash
cd ~/projects/LangChainRAG-VibeCoding-
PYTHONPATH=backend CORS_ORIGINS=http://127.0.0.1:5174,http://localhost:5174 .venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8001
```

看到 `Uvicorn running on http://0.0.0.0:8001` 后，保持这个终端打开。

### 终端 B：前端

```bash
cd ~/projects/LangChainRAG-VibeCoding-/frontend
VITE_API_BASE_URL=http://127.0.0.1:8001/api/v1 npm run dev -- --host 0.0.0.0 --port 5174
```

看到 Vite 显示本地地址后，保持这个终端打开，在 Windows 浏览器打开 <http://127.0.0.1:5174/>。

如果提示 `Address already in use` 或端口已被占用，先打开上面的两个地址检查服务。能正常访问就无需重复启动；不要同时运行两份相同端口的服务。结束服务时，在各自终端按 `Ctrl+C`。

## 3. 在页面里测试

1. 打开 <http://127.0.0.1:5174/>，使用你之前注册的**网站账号**登录；没有账号就自行注册。网站账号和阿里云 API Key 是两回事，不要把 API Key 填进登录框。
2. 在「问答」中输入 `学业奖学金的评审条件是什么？`。预期：出现回答和资料引用，可以查看出处。此前本机实测得到 1 条引用。
3. 再输入 `学校食堂今天的红烧肉多少钱？`。预期：显示「证据不足」或类似拒答提示，不应编造价格，也不应出现引用。此前本机实测为拒答、0 条引用。
4. 刷新页面，检查刚才的对话是否仍能在历史记录中打开；再试「新建对话」。

问答会调用队友的 Chroma、嵌入模型和阿里云大模型，必须能联网。第 2、3 步会产生少量模型 API 调用费用。

## 4. 检查后端状态

在 WSL 终端中执行：

```bash
curl -s http://127.0.0.1:8001/health/ready | python3 -m json.tool
```

`status` 为 `ready` 时，配置及检索服务检查通过。若为 `degraded`，看 `components` 中哪一项的 `ok` 是 `false`：

- `llm`：检查项目根目录 `.env` 中的 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL` 是否都已填写，然后重启后端。当前使用百炼时，Base URL 应复制 API Key 页面**左侧的 OpenAI 兼容地址**，模型名可填 `qwen-plus`。
- `chroma` 或 `embedding`：检查网络；如果队友的远端服务中断，联系部署服务的队友。
- 页面提示 `Failed to fetch`：先确认后端仍在运行，再确认前端启动命令中的 API 地址是 `http://127.0.0.1:8001/api/v1`。
- 浏览器使用 `localhost:5174`，后端日志出现 `OPTIONS ... 400 Bad Request`：这是跨域来源不匹配。直接打开 `http://127.0.0.1:5174/`；下次按本文件更新后的后端命令启动，也可同时使用 `localhost:5174`。
- 问答报 401、403 或模型不存在：核对 API Key、Base URL 所属业务空间和模型名，并重启后端。不要把完整 Key 发给别人或提交到 Git。

项目使用队友已经建好的 Chroma 集合 `chunks`，**本地测试不需要重新建库**。根目录 `.env` 只供后端读取；前端启动命令通过 `VITE_API_BASE_URL` 指向后端。

## 5. 可选：运行自动检查

以下命令适合在修改代码后运行。先停止正在运行的服务，或在第三个 WSL 终端执行。

```bash
cd ~/projects/LangChainRAG-VibeCoding-
PYTHONPATH=backend .venv/bin/python -m pytest backend/tests -q
```

```bash
cd ~/projects/LangChainRAG-VibeCoding-/frontend
npm run test
npm run lint
npm run build
```

这些检查主要验证代码；能否完成真实问答，仍以上面的页面测试为准。修改根目录 `.env` 或后端代码后，必须重启后端才能读取新配置；修改前端 API 地址后，必须重启 Vite。

## 6. 环境丢失时再安装

当前本机已完成安装，平时不需要重复执行。如果以后删除了 `.venv` 或 `node_modules`，在 WSL 中恢复：

```bash
cd ~/projects/LangChainRAG-VibeCoding-
uv sync
```

```bash
cd ~/projects/LangChainRAG-VibeCoding-/frontend
npm ci
```

根目录 `.env` 是本机私有配置，包含 API Key；不要覆盖它，也不要提交到 Git。
