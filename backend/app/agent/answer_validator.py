"""Validate answer citation markers before anything is streamed to the client."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Sequence


_CITATION_RE = re.compile(r"\[(\d+)]")


@dataclass(frozen=True)
class ValidatedAnswer:
    answer: str
    citations: list[dict]
    valid: bool
    reason: str = ""


def validate_answer_citations(answer: str, citations: Sequence[dict]) -> ValidatedAnswer:
    """Reject missing/unknown markers and align the visible numbering with emitted sources."""
    numbers = [int(value) for value in _CITATION_RE.findall(answer)]
    if not answer.strip():
        return ValidatedAnswer(answer, [], False, "模型返回了空答案")
    if not numbers:
        return ValidatedAnswer(answer, [], False, "回答没有引用任何证据")
    if any(number < 1 or number > len(citations) for number in numbers):
        return ValidatedAnswer(answer, [], False, "回答包含不存在的引用编号")

    ordered_old_numbers = list(dict.fromkeys(numbers))
    remap = {old: new for new, old in enumerate(ordered_old_numbers, start=1)}
    normalized = _CITATION_RE.sub(lambda match: f"[{remap[int(match.group(1))]}]", answer)
    selected = [dict(citations[old - 1]) for old in ordered_old_numbers]
    return ValidatedAnswer(normalized, selected, True)
