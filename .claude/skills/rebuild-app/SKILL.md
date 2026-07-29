---
name: rebuild-app
description: 重建 RAG 知识库问答系统的依赖和环境。当用户说"重建"、"重新安装"、"重置环境"、"rebuild"、"重装依赖"、"清理重建"、"/rebuild-app"时使用此技能。
user-invocable: true
---

# 重建 RAG 知识库问答系统

重新安装依赖、重置数据库、重建向量索引。

## 重建级别

### 级别 1：仅重装依赖（保留数据）

当依赖出现问题、模块找不到时使用：

```bash
cd "d:/projects/VibeCoding/LangChainRAG项目"

# 后端依赖重装
./venv/Scripts/pip install -r backend/requirements.txt --no-cache-dir

# 前端依赖重装
cd frontend && rm -rf node_modules && npm install && cd ..
```

### 级别 2：重置数据库 + 向量库（⚠️ 数据丢失）

当数据损坏或需要全新开始时使用：

```bash
cd "d:/projects/VibeCoding/LangChainRAG项目"

# 删除所有持久化数据
rm -f data/rag_system.db
rm -rf data/chromadb/*
rm -rf data/uploads/*
rm -f data/bm25_index.pkl

# 重新初始化数据库 + 种子数据
PYTHONPATH=backend ./venv/Scripts/python -X utf8 backend/scripts/seed.py
```

### 级别 3：完全重建（⚠️ 一切从头开始）

当环境彻底出问题时使用：

```bash
cd "d:/projects/VibeCoding/LangChainRAG项目"

# 删除虚拟环境
rm -rf venv/

# 重新创建虚拟环境
python -m venv venv

# 安装后端依赖
./venv/Scripts/pip install -r backend/requirements.txt

# 安装前端依赖
cd frontend && rm -rf node_modules && npm install && cd ..

# 初始化数据库
PYTHONPATH=backend ./venv/Scripts/python -X utf8 backend/scripts/seed.py
```

## 重建流程

1. 确认重建级别（询问用户如果没有指定）
2. 停止正在运行的服务
3. 执行对应级别的命令
4. 验证：启动后端，检查 `/health` 端点

## 注意事项

- 级别 2 和 3 会**永久删除数据**，执行前确认
- 级别 3 需要重新下载 Embedding 模型（~400MB），耗时较长
- 重建后需要重新上传知识库文档
