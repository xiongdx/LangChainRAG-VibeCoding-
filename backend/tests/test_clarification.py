from app.agent.clarification import detect_clarification


def candidate(chunk_id: str, text: str):
    return (chunk_id, text, {"section": "测试条款", "scope": "杭州研究院"}, 0.03)


def test_ticket_loss_requires_ticket_type():
    decision = detect_clarification(
        "按报销办法票找不到了，我应该补公司那边的什么材料？",
        [candidate("FIN-005", "增值税发票需复印件；城市间差旅交通票据需订票记录。")],
    )
    assert decision is not None
    assert decision.missing_fields == ("票据类型",)


def test_ticket_loss_with_explicit_type_does_not_clarify():
    decision = detect_clarification(
        "增值税发票丢失后要补什么材料？",
        [candidate("FIN-005", "增值税发票需复印件；城市间差旅交通票据需订票记录。")],
    )
    assert decision is None


def test_competing_degree_requirements_require_category():
    decision = detect_clarification(
        "按这两份成果要求，竞赛二等奖排第四够用吗？",
        [candidate("DEG-004", "学位论文要求排名前三；毕业论文要求排名前五。")],
    )
    assert decision is not None
    assert decision.missing_fields == ("成果要求类别",)


def test_utility_subsidy_requires_status_and_level():
    decision = detect_clarification(
        "按见面会材料，我每月能领多少度电？",
        [candidate("SLD-002", "西电学籍学生：本科和硕士10度，博士12度。")],
    )
    assert decision is not None
    assert decision.missing_fields == ("学籍", "培养层次")


def test_scholarship_amount_requires_grade_when_evidence_branches():
    decision = detect_clarification(
        "硕士学业奖学金多少钱？",
        [candidate("SCH-001", "研一标准另定，研二和研三按等级发放。")],
    )
    assert decision is not None
    assert "年级" in decision.missing_fields
