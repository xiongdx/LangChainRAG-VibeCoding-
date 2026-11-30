# 西电杭州研究院规章问答

奖学金怎么评？申请学位需要哪些条件？报销要准备什么材料？这个项目想让研究生直接用问题查办事规定，并顺着回答找到原文件的页码或条款。

语料已经整理好。[`chunks.jsonl`](corpus/chunks.jsonl) 里是切分好的片段和出处，原件、评测题和重建方法见 [语料说明](corpus/README.md)。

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

## 接下来

后端待接入这批语料、远端 Chroma 和 Ollama。Agent、提示词和前端也会按学校规章问答场景调整。

## 许可证

MIT
