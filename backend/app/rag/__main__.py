"""在项目根目录运行 python -m backend.app.rag 导入语料。"""

import argparse
import asyncio
from pathlib import Path

from .indexer import index_corpus


def main() -> None:
    parser = argparse.ArgumentParser(description="将校规 JSONL 语料导入 .env 配置的 Chroma 集合")
    parser.add_argument("path", nargs="?", type=Path, help="语料文件，默认读取 RAG_CORPUS_PATH 或项目语料")
    args = parser.parse_args()
    count = asyncio.run(index_corpus(args.path))
    print(f"已写入 {count} 个规章片段")


if __name__ == "__main__":
    main()
