"""Run the team's retrieval or QA implementation on the evaluation datasets."""

import argparse
import asyncio
from datetime import datetime
import json
import os
from pathlib import Path
from statistics import mean, median
import subprocess
import sys
from time import perf_counter
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def load_questions(split="test"):
    rows = []
    splits = ("dev", "test") if split == "all" else (split,)
    for name in splits:
        source = ROOT / "evaluation" / "data" / f"{name}.jsonl"
        with source.open(encoding="utf-8-sig") as file:
            group = [json.loads(line) for line in file if line.strip()]
        count = 15 if name == "dev" else 65
        expected_ids = [f"{name.upper()}-{position:03d}" for position in range(1, count + 1)]
        if [row["id"] for row in group] != expected_ids:
            raise ValueError(f"{source.name} 的题号或题数有误，应为 {expected_ids[0]} 至 {expected_ids[-1]}")
        rows.extend(group)
    return rows


def write_result(file, row):
    file.write(json.dumps(row, ensure_ascii=False) + "\n")
    file.flush()


def retrieval_metrics(rows, questions, top_k):
    recalls, reciprocal_ranks, fully_supported = [], [], []
    by_id = {row["question_id"]: row for row in rows}
    for question in questions:
        gold = set(question["gold_chunk_ids"])
        if not gold:
            continue
        retrieved = by_id[question["id"]]["ranked_chunk_ids"]
        hits = gold.intersection(retrieved)
        first = next((rank for rank, item in enumerate(retrieved, 1) if item in gold), None)
        recalls.append(len(hits) / len(gold))
        reciprocal_ranks.append(1 / first if first else 0)
        fully_supported.append(hits == gold)
    return {
        "answerable_count": len(recalls),
        f"recall@{top_k}": mean(recalls),
        f"mrr@{top_k}": mean(reciprocal_ranks),
        f"all_evidence@{top_k}": mean(fully_supported),
        "median_retrieval_ms": median(row["latency_ms"] for row in rows),
    }


async def run_method(file, method, search, questions, k):
    rows = []
    for question in questions:
        qid = question["id"]
        try:
            start = perf_counter()
            hits = await search(question["question"], top_k=k)
            latency_ms = (perf_counter() - start) * 1000
        except Exception as error:
            print(f"{method} 在 {qid} 失败（{type(error).__name__}）", flush=True)
            return {"status": "failed", "completed": len(rows), "failed_at": qid, "error_type": type(error).__name__}
        row = {
            "question_id": qid,
            "method": method,
            "ranked_chunk_ids": [hit.chunk_id for hit in hits[:k]],
            "latency_ms": latency_ms,
        }
        write_result(file, row)
        rows.append(row)
        if len(rows) % 10 == 0 or len(rows) == len(questions):
            print(f"{method} {len(rows)}/{len(questions)}", flush=True)
    return {"status": "complete", "completed": len(rows), **retrieval_metrics(rows, questions, k)}


async def run_retrieval(out, questions, k, keyword_only):
    from app.core.readiness import check_readiness
    from app.rag import dense_search, hybrid_search, sparse_search

    results = {}
    with (out / "predictions.jsonl").open("w", encoding="utf-8", newline="\n") as file:
        results["keyword"] = await run_method(file, "keyword", sparse_search, questions, k)
        if keyword_only:
            return results
        print("检查共享 Chroma 和 Ollama…", flush=True)
        components = (await check_readiness())["components"]
        unavailable = [name for name in ("chroma", "embedding") if not components[name]["ok"]]
        if unavailable:
            print("远端未就绪：" + "、".join(unavailable), flush=True)
            for method in ("vector", "hybrid"):
                results[method] = {"status": "skipped", "unavailable": unavailable}
            return results
        results["vector"] = await run_method(file, "vector", dense_search, questions, k)
        if results["vector"]["status"] == "complete" and results["keyword"]["status"] == "complete":
            results["hybrid"] = await run_method(file, "hybrid", hybrid_search, questions, k)
        else:
            results["hybrid"] = {"status": "skipped", "reason": "单路检索未完整跑完"}
    return results


async def run_qa(out, questions):
    from app.config import get_settings
    from app.core.readiness import check_readiness

    if not get_settings().llm_configured:
        print("大模型未配置，请检查 .env 中的 LLM_BASE_URL、LLM_API_KEY 和 LLM_MODEL。", flush=True)
        return {"status": "skipped", "reason": "llm_not_configured"}
    components = (await check_readiness())["components"]
    unavailable = [name for name, state in components.items() if not state["ok"]]
    if unavailable:
        print("问答依赖未就绪：" + "、".join(unavailable), flush=True)
        return {"status": "skipped", "unavailable": unavailable}

    from app.agent.rag_chain import retrieve_and_generate

    with (out / "answers.jsonl").open("w", encoding="utf-8", newline="\n") as file:
        for index, question in enumerate(questions, 1):
            qid = question["id"]
            done = None
            metadata = {}
            start = perf_counter()
            async for event, payload in retrieve_and_generate(question["question"]):
                if event == "metadata":
                    metadata = payload
                elif event == "done":
                    done = payload
                elif event == "error":
                    break
            if done is None or not done.get("answer", "").strip():
                print(f"问答链在 {qid} 未返回完整回答，请检查模型服务。", flush=True)
                return {"status": "failed", "completed": index - 1, "failed_at": qid}
            write_result(file, {
                "question_id": qid,
                "answer": done["answer"],
                "action": "refuse" if done.get("refused") else "answer",
                "citations": done.get("citations", []),
                "refusal_reason": done.get("refusal_reason", metadata.get("refusal_reason")),
                "evidence_confidence": done.get("evidence_confidence", metadata.get("evidence_confidence")),
                "latency_ms": (perf_counter() - start) * 1000,
            })
            if index % 5 == 0 or index == len(questions):
                print(f"问答 {index}/{len(questions)}", flush=True)
    return {"status": "complete", "completed": len(questions)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("retrieval", "keyword", "qa"), default="retrieval")
    parser.add_argument("--split", choices=("dev", "test", "all"), default="all", help="Dataset split (default: all)")
    parser.add_argument("--k", type=int, help="Top K for retrieval mode (default: 5)")
    args = parser.parse_args()
    if args.k is not None and args.k < 1:
        parser.error("--k 应为正整数")
    if args.mode == "qa" and args.k is not None:
        parser.error("问答模式使用项目自己的检索配置，请省略 --k")
    k = args.k or 5

    questions = load_questions(args.split)
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:6]
    out = ROOT / "data" / "evaluation-runs" / run_id
    out.mkdir(parents=True)
    print(f"评测 {args.split} 的 {len(questions)} 道题。结果目录 {out}", flush=True)
    if args.mode == "qa":
        results = {"qa": asyncio.run(run_qa(out, questions))}
    else:
        results = asyncio.run(run_retrieval(out, questions, k, args.mode == "keyword"))
    complete = all(result["status"] == "complete" for result in results.values())
    summary = {"mode": args.mode, "split": args.split, "test_count": len(questions), "complete": complete, "results": results}
    if args.mode != "qa":
        summary["top_k"] = k
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"已保存 {out / 'summary.json'}", flush=True)
    return 0 if complete else 1


if __name__ == "__main__":
    environment = ROOT / ".venv"
    interpreter = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if interpreter.is_file() and Path(sys.prefix).resolve() != environment.resolve():
        raise SystemExit(subprocess.call([str(interpreter), "-X", "utf8", str(Path(__file__).resolve()), *sys.argv[1:]]))
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT / "backend"))
    raise SystemExit(main())
