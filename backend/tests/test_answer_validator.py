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


def test_rejects_uncited_factual_list_item():
    answer = "材料包括：\n\n- 申请表需要导师签字[1]\n- 学年鉴定表也需要提交"
    result = validate_answer_citations(answer, citations())
    assert result.valid is False
    assert "事实段落缺少引用" in result.reason


def test_allows_heading_followed_by_cited_paragraphs():
    answer = "## 办理要求\n\n申请表需要导师签字[1]。\n\n学年鉴定表也需要提交[2]。"
    result = validate_answer_citations(answer, citations())
    assert result.valid is True
