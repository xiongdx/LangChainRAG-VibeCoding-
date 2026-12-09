from app.agent.answer_validator import validate_answer_citations


def citations():
    return [
        {"chunk_id": "A", "doc_title": "甲"},
        {"chunk_id": "B", "doc_title": "乙"},
        {"chunk_id": "C", "doc_title": "丙"},
    ]


def test_rejects_answer_without_citation_marker():
    result = validate_answer_citations("奖学金为八千元。", citations())
    assert result.valid is False
    assert "没有引用" in result.reason


def test_rejects_unknown_citation_marker():
    result = validate_answer_citations("奖学金为八千元[4]。", citations())
    assert result.valid is False
    assert "不存在" in result.reason


def test_filters_and_renumbers_used_citations_by_first_appearance():
    result = validate_answer_citations("第二项规则[3]，第一项规则[1]，再次引用[3]。", citations())
    assert result.valid is True
    assert result.answer == "第二项规则[1]，第一项规则[2]，再次引用[1]。"
    assert [item["chunk_id"] for item in result.citations] == ["C", "A"]
