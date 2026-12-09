"""Deterministic clarification rules for recurring ambiguous regulations questions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


Candidate = tuple[str, str, dict, float]


@dataclass(frozen=True)
class ClarificationDecision:
    question: str
    missing_fields: tuple[str, ...]
    reason: str


def _contains_any(text: str, values: Sequence[str]) -> bool:
    return any(value in text for value in values)


def detect_clarification(
    question: str,
    candidates: Sequence[Candidate],
) -> ClarificationDecision | None:
    """Return a clarification only when retrieved evidence exposes distinct rule branches."""
    normalized = "".join(question.lower().split())
    evidence = "\n".join(
        " ".join(
            str(value)
            for value in (
                content,
                metadata.get("section", ""),
                metadata.get("scope", ""),
                metadata.get("source_file", ""),
            )
        )
        for _, content, metadata, _ in candidates
    )

    ticket_lost = _contains_any(normalized, ("票找不到", "票丢", "票据丢失", "票遗失"))
    ticket_type_given = _contains_any(
        normalized,
        ("增值税发票", "普通发票", "专用发票", "火车票", "飞机票", "船票", "交通票"),
    )
    if ticket_lost and not ticket_type_given:
        return ClarificationDecision(
            "请确认丢失的是增值税发票，还是火车票、飞机票等城市间差旅交通票据？",
            ("票据类型",),
            "不同票据类型需要补交的材料不同",
        )

    result_ambiguous = _contains_any(normalized, ("两份成果要求", "够用吗", "能毕业吗", "能申请学位吗"))
    result_type_given = _contains_any(normalized, ("学位论文", "申请学位", "毕业论文", "毕业要求"))
    if (
        result_ambiguous
        and not result_type_given
        and "学位论文" in evidence
        and "毕业论文" in evidence
    ):
        return ClarificationDecision(
            "请确认你要判断的是申请学位的成果要求，还是毕业论文的成果要求？",
            ("成果要求类别",),
            "申请学位与毕业论文采用不同的成果门槛",
        )

    utility_question = _contains_any(normalized, ("多少度电", "水电费补贴", "电费补贴"))
    level_given = _contains_any(normalized, ("本科", "硕士", "博士"))
    xidian_status_given = _contains_any(normalized, ("西电学籍", "西安电子科技大学学籍"))
    if utility_question and "本科和硕士" in evidence and "博士" in evidence:
        missing: list[str] = []
        if not xidian_status_given and "西电学籍" in evidence:
            missing.append("学籍")
        if not level_given:
            missing.append("培养层次")
        if missing:
            return ClarificationDecision(
                "请确认你是否为西电学籍，以及属于本科、硕士还是博士？",
                tuple(missing),
                "水电补贴受学籍和培养层次影响",
            )

    scholarship_amount = "奖学金" in normalized and _contains_any(
        normalized, ("多少钱", "金额", "标准", "比例", "覆盖率")
    )
    grade_given = _contains_any(
        normalized,
        ("研一", "研二", "研三", "一年级", "二年级", "三年级", "第一学年", "第二学年", "第三学年"),
    )
    evidence_has_multiple_grades = "研一" in evidence and _contains_any(evidence, ("研二", "研三"))
    if scholarship_amount and not grade_given and evidence_has_multiple_grades:
        return ClarificationDecision(
            "请确认你是研一、研二还是研三，以及硕士或博士培养层次？",
            ("年级", "培养层次"),
            "学业奖学金标准随年级和培养层次变化",
        )

    return None
