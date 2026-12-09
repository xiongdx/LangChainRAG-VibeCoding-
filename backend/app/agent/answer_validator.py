"""Validate answer citation markers before anything is streamed to the client."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Sequence


_CITATION_RE = re.compile(r"\[(\d+)]")
_LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)、]\s*)")
_TABLE_SEPARATOR_RE = re.compile(r"^\s*\|?(?:\s*:?-{3,}:?\s*\|)+\s*$")


@dataclass(frozen=True)
class ValidatedAnswer:
    answer: str
    citations: list[dict]
    valid: bool
    reason: str = ""


def _claim_blocks(answer: str) -> list[str]:
    """Extract paragraphs/list rows that can independently assert factual conclusions."""
    blocks: list[str] = []
    for paragraph in re.split(r"\n\s*\n", answer.strip()):
        lines = [line.strip() for line in paragraph.splitlines() if line.strip()]
        if not lines:
            continue
        if all(line.startswith("#") for line in lines):
            continue
        if any(_LIST_ITEM_RE.match(line) for line in lines):
            blocks.extend(line for line in lines if _LIST_ITEM_RE.match(line))
            continue
        if all("|" in line for line in lines):
            data_rows = [line for line in lines if not _TABLE_SEPARATOR_RE.match(line)]
            blocks.extend(data_rows[1:] if len(data_rows) > 1 else data_rows)
            continue
        content = " ".join(line for line in lines if not line.startswith("#"))
        if content and not content.rstrip().endswith(("：", ":")):
            blocks.append(content)
    return blocks


def validate_answer_citations(answer: str, citations: Sequence[dict]) -> ValidatedAnswer:
    """Reject missing/unknown markers and align the visible numbering with emitted sources."""
    numbers = [int(value) for value in _CITATION_RE.findall(answer)]
    if not answer.strip():
        return ValidatedAnswer(answer, [], False, "模型返回了空答案")
    if not numbers:
        return ValidatedAnswer(answer, [], False, "回答没有引用任何证据")
    if any(number < 1 or number > len(citations) for number in numbers):
        return ValidatedAnswer(answer, [], False, "回答包含不存在的引用编号")

    uncited = [block for block in _claim_blocks(answer) if not _CITATION_RE.search(block)]
    if uncited:
        preview = re.sub(r"\s+", " ", uncited[0])[:60]
        return ValidatedAnswer(answer, [], False, f"事实段落缺少引用：{preview}")

    ordered_old_numbers = list(dict.fromkeys(numbers))
    remap = {old: new for new, old in enumerate(ordered_old_numbers, start=1)}
    normalized = _CITATION_RE.sub(lambda match: f"[{remap[int(match.group(1))]}]", answer)
    selected = [dict(citations[old - 1]) for old in ordered_old_numbers]
    return ValidatedAnswer(normalized, selected, True)
