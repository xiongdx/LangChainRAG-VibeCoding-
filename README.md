# 西电杭州研究院规章问答

奖学金怎么评？申请学位需要哪些条件？报销要准备什么材料？这个项目想让研究生直接用问题查办事规定，并顺着回答找到原文件的页码或条款。

## 语料与评测

语料来自 8 份研究生规章、年级通知和说明材料，共整理出 195 个片段。内容涵盖奖学金、综合测评、学位与毕业、必修环节、违纪处分和财务报销。

| 文件 | 用途 |
| --- | --- |
| [`chunks.jsonl`](corpus/chunks.jsonl) | 建库入口，每行一个片段。|
| [`raw/`](corpus/raw/) 和 [`sources.jsonl`](corpus/sources.jsonl) | 原件和来源清单。可用 [CSV 预览](corpus/语料预览.csv) 浏览整理后的片段。|
| [开发集](corpus/eval/dev.jsonl) | 10 题，用于调检索参数。|
| [测试集](corpus/eval/test.jsonl) | 22 题，方案确定后用于统一评测。|

建库只读取 `chunks.jsonl`，保留 `chunk_id` 和正文 `text`。引用用 `source_file`、`section` 和起止页码 `page_start`、`page_end`。PDF 页码从 1 开始，财务 Word 按条款定位。`scope` 和 `source_type` 用来核对适用对象、年份和来源类型。

对比三种检索时，使用同一份语料、题目和 `top_k`。`gold_chunk_ids` 标出参考证据，`reference_answer` 是参考答案。`evidence_mode=all` 表示要找齐所列证据。无法从语料作答的题单独检查拒答。

在项目根目录运行 `python corpus/scripts/validate.py` 可以检查原件、片段 ID 和评测引用。清洗细节和重建步骤见 [完整语料说明](corpus/README.md)。

## 本地启动与测试

第一次克隆项目的协作者，请从 [克隆后运行指南](docs/GETTING_STARTED.md) 开始。个人 WSL 环境的 8001/5174 端口操作见 [WSL 本地启动与测试](docs/LOCAL_RUN_AND_TEST.md)。

## 快速准备

在项目根目录选择一种方式安装依赖，建议使用虚拟环境。

### 使用 uv

```bash
uv sync
```

### 使用 pip

```bash
pip install .
```

### 配置远端服务

首次配置时，把 [`.env.example`](.env.example) 复制为 `.env`，填入远端 Chroma 和 Ollama 的地址、Ollama 嵌入模型名，以及 LLM 的 API 地址、密钥和模型名。

当前共享检索服务的配置为：

```env
CHROMA_URL=http://116.62.219.196:8000
CHROMA_COLLECTION=chunks
EMBEDDING_BASE_URL=http://116.62.219.196:11434
EMBEDDING_MODEL=bge-m3
```

集合已经建好时不需要重新运行建库命令。完整问答和后端拒答仍必须配置 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`；三项为空只能使用本地稀疏检索，不能完成答案生成。

启动后可检查所有依赖：

```bash
curl http://localhost:8000/health/ready
```

返回 `ready` 表示 BM25、Chroma、Ollama 模型和 LLM 配置均可用；返回 `degraded` 时，响应中的 `components` 会指出具体故障。远程端口连接被拒绝时，请检查服务是否监听 `0.0.0.0`、容器端口映射、云安全组和系统防火墙。不要把 Chroma/Ollama 无限制暴露到公网，建议仅允许组员 IP 或通过内网/VPN 访问。

## 使用 RAG

以下命令在项目根目录执行。用 pip 安装依赖时，去掉命令开头的 `uv run`。

### 建库

在 `.env` 中设置 `CHROMA_URL`、`CHROMA_COLLECTION`、`EMBEDDING_BASE_URL` 和 `EMBEDDING_MODEL`。嵌入模型使用远端 Ollama 上的 `bge-m3`。

```bash
uv run python -m backend.app.rag
```

命令默认读取已切分的 `corpus/chunks.jsonl`，用 Ollama 生成嵌入，将片段 ID、正文、出处和向量写入远端 Chroma。重复导入会更新同 ID 的记录。脚本可以从 `backend.app.rag` 导入 `index_corpus`，用 `await index_corpus()` 拿到导入的片段数。

更换语料时，设置 `RAG_CORPUS_PATH` 和对应的 Chroma 集合，让建库和检索使用同一份语料。

### 验证检索

下面用默认语料中的一道题核对检索结果。先用 `sparse` 验证本地 BM25。入库完成后，把命令里的 `sparse` 换成 `dense` 或 `hybrid` 验证远端检索。

```bash
uv run python - sparse <<'PY'
import asyncio
import sys

from backend.app.rag import dense_search, hybrid_search, sparse_search

searches = {
    "dense": dense_search,
    "sparse": sparse_search,
    "hybrid": hybrid_search,
}
question = "研二硕士二等学业奖学金每人多少、覆盖比例多少？"
hits = asyncio.run(searches[sys.argv[1]](question, top_k=5))

for hit in hits:
    print(f"\n{hit.chunk_id}  {hit.score:.4f}  {hit.metadata.get('section', '')}")
    print(hit.text[:150])

assert any(hit.chunk_id == "SCH-010" for hit in hits), "前 5 条未命中参考片段 SCH-010"
PY
```


### Agent 调用

在 `backend/app` 下的 Agent 代码里，从 `app.rag` 导入检索函数。在异步函数中调用 `await hybrid_search(question, top_k=5)` 就能拿到命中片段。

| 函数 | 用途 |
| --- | --- |
| `dense_search` | 调用 Ollama 生成问题向量，再查 Chroma。适合语义检索。|
| `sparse_search` | 在本地语料上做 BM25 检索。适合条款号、材料名等关键词。|
| `hybrid_search` | 用 RRF 合并两路排名。现有问答链调用这个入口。|

三个函数都返回 `SearchHit` 列表，每条有 `chunk_id`、`text`、`metadata` 和 `score`。Agent 用 `text` 作为回答依据，用 `metadata` 中的 [出处字段](#语料与评测) 生成引用。

混合检索在单路故障时会自动退化为仍可用的一路；只有稠密和稀疏两路都失败时才返回明确错误。

### 回答、追问与拒答

问答链在生成答案前会调用 `backend/app/agent/refusal.py` 做证据充分性审查，并返回 `answer`、`clarify`、`refuse` 三种动作。候选片段直接覆盖问题条件时回答；资料可能支持但用户缺少年级、年份、培养层次等关键条件时追问；资料本身缺少答案、涉及个人记录或超出知识库范围时拒答。同一问题、同一证据快照的审查结果会在进程内复用，查询改写也使用低温度缓存，减少重复提问时的结果漂移。

常见歧义由确定性规则先处理：票据丢失但未说明票据类型、未区分申请学位与毕业论文成果要求、水电补贴未说明学籍或培养层次、奖学金金额未说明年级时，会直接追问。综合测评权重、票据丢失、水电补贴和成果要求另有不含答案的固定检索术语，用于稳定召回分散证据。问答链默认对每个查询变体取 8 条候选，再做跨查询 RRF 聚合。

SSE 的 `metadata` 和 `done` 会返回 `action`。追问额外返回 `clarification_question` 和 `missing_fields`，前端显示“需要补充信息”，用户回答后会结合对话历史重新检索。拒答返回 `refused: true`、`refusal_reason` 与零条引用。正常回答在发送前校验 `[N]` 引用编号，只下发正文实际使用且编号一致的来源；两次生成仍无法通过引用校验时会安全拒答。

引用校验还要求每个事实段落、列表项和数据表行都带有效引用，避免一段答案只在开头引用一次、后续结论却没有证据覆盖。

相关环境变量：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `REFUSAL_ENABLED` | `true` | 是否启用生成前证据审查。 |
| `REFUSAL_FAIL_CLOSED` | `true` | 审查异常时是否安全拒答；生产环境建议保持开启。 |
| `REFUSAL_JUDGE_MAX_TOKENS` | `512` | 审查器最大输出 token。 |
| `REFUSAL_MAX_EVIDENCE_CHARS` | `12000` | 送入审查器的候选证据最大字符数。 |
| `REFUSAL_ANSWER` | 见 `.env.example` | 可覆盖面向用户的拒答文案。 |

离线验证（不调用 LLM、Chroma 或 Ollama）：

```bash
pytest backend/tests/test_refusal.py -q
```

## 接下来

前端已按研究生规章问答场景重建，开发与构建命令见 [前端说明](frontend/README.md)。后续可根据评测结果继续调整检索、提示词与拒答阈值。

## 许可证

MIT
