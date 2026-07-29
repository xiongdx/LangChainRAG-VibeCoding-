---
name: unit-test
description: 为 RAG 知识库问答系统创建单元测试、执行测试、生成测试报告。当用户说"写测试"、"单元测试"、"测试一下"、"跑测试"、"test"、"/unit-test"时使用此技能。
user-invocable: true
---

# 单元测试技能

为 RAG 企业级知识库问答系统创建并执行单元测试，生成测试报告。

## 技术选型

- **后端**: **pytest** + **pytest-asyncio** + **httpx**（AsyncClient 测试 FastAPI）
- **前端**: **Vitest**（可选，与 Vite 共享配置）

---

## 执行流程

### 第一步：环境准备

检查测试框架是否已安装：

```bash
cd "d:/projects/VibeCoding/LangChainRAG项目"
./venv/Scripts/python -m pytest --version
```

如果未安装：
```bash
./venv/Scripts/pip install pytest pytest-asyncio httpx
```

检查 `backend/pytest.ini` 是否存在，如不存在则创建：

```ini
[pytest]
asyncio_mode = auto
testpaths = backend/tests
pythonpath = backend
```

### 第二步：确定测试目标

询问用户想测试哪个模块（如果用户没说）：

| 模块 | 测试文件 | 说明 |
|------|---------|------|
| 认证服务 | `test_auth.py` | 密码哈希、JWT 生成/验证、注册/登录 API |
| RAG 流水线 | `test_rag_pipeline.py` | 文档加载、中文分块、向量化、检索 |
| 知识库 API | `test_kb_api.py` | 文档上传、列表、删除、统计 |
| 聊天 API | `test_chat.py` | 会话管理、SSE 流式问答 |
| 管理后台 | `test_admin.py` | 用户管理、系统统计、审计日志 |
| 全部模块 | 以上所有 | 一次性覆盖所有可测试代码 |

### 第三步：编写测试文件

根据用户选择的模块，在 `backend/tests/` 目录下创建对应的测试文件。

编写测试时遵守：
- 每个函数/方法至少覆盖：正常情况、边界情况、异常情况
- 测试描述用中文（用户友好）
- 使用 `describe` / `it` 概念组织测试（通过 pytest class 或注释分隔）
- 依赖外部 API 的测试（Embedding、LLM）使用 `pytest.mark.skip` 跳过
- 数据库测试使用独立 SQLite（`:memory:`），不影响 `data/rag_system.db`
- 使用 `conftest.py` 的 fixtures（`client`, `admin_token`, `user_token`）

### 第四步：执行测试

```bash
cd "d:/projects/VibeCoding/LangChainRAG项目"
PYTHONPATH=backend ./venv/Scripts/python -m pytest backend/tests/ -v --tb=short
```

常用选项：
- `-v` — 详细输出，显示每个测试名称
- `--tb=short` — 简短的错误回溯
- `-k "关键词"` — 只运行匹配的测试
- `--co` — 显示测试覆盖率（需安装 pytest-cov）

### 第五步：生成测试报告

运行完测试后，以表格形式给出报告：

| 项目 | 内容 |
|------|------|
| 总测试数 | X 个 |
| ✅ 通过 | X 个 |
| ❌ 失败 | X 个 |
| ⏭️ 跳过 | X 个 |
| ⏱️ 耗时 | X.XXs |

如果有失败，逐个列出：
- 📁 文件路径
- 📍 行号
- ❓ 失败原因
- 🎯 期望值 vs 📊 实际值

---

## Gate Mode（预提交检查模式）

当作为 gitcommit-agent 的预提交门禁被调用时，切换为此模式：

1. **运行全部已有测试** — 不写新测试，只执行已有测试：
   ```bash
   PYTHONPATH=backend ./venv/Scripts/python -m pytest backend/tests/ -v --tb=short
   ```

2. **写入标记文件**（必须）— 测试完成后写 `.claude/checks/test-result.json`：
   ```json
   {
     "passed": true,
     "total": 35,
     "failed": 0,
     "duration": "2.34s",
     "timestamp": "2026-07-28T18:30:00+08:00"
   }
   ```

3. 如果有测试失败，设置 `"passed": false` 并附上失败详情：
   ```json
   {
     "passed": false,
     "total": 35,
     "failed": 2,
     "failures": [
       { "file": "test_auth.py", "test": "应该拒绝弱密码", "reason": "expected 422, got 201" }
     ],
     "timestamp": "2026-07-28T18:30:00+08:00"
   }
   ```

4. 时间戳获取：
   ```bash
   python -c "from datetime import datetime, timezone, timedelta; print(datetime.now(timezone(timedelta(hours=8))).isoformat())"
   ```

---

## 注意事项

- 数据库测试使用独立 SQLite，不影响 `data/rag_system.db`
- 依赖外部 API 的测试（Embedding、LLM 调用）会被跳过，避免消耗配额
- 测试前会自动创建所需的目录和文件
- 每次写测试后**立即运行**，确认测试本身正确
- 使用 `conftest.py` 共享 fixtures，避免重复代码
- Mock 外部依赖（如 Redis、DashScope API）时使用 `unittest.mock`
