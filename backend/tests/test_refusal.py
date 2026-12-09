"""后端拒答模块测试，不依赖外部 LLM、Chroma 或 Ollama。"""

from types import SimpleNamespace

import pytest


class FakeJudge:
    def __init__(self, payload):
        self.payload = payload
        self.calls = 0

    async def ainvoke(self, messages):
        self.calls += 1
        return SimpleNamespace(content=self.payload)


def candidate(chunk_id="SCH-010"):
    return (
        chunk_id,
        "研二硕士二等学业奖学金每人8000元，覆盖比例为20%。",
        {
            "source_file": "研究生学业奖学金评审实施细则.pdf",
            "section": "第九条",
            "scope": "研究生",
            "page_start": 4,
            "page_end": 4,
        },
        0.032,
    )


@pytest.mark.asyncio
async def test_no_candidates_refuses_without_calling_llm():
    from app.agent.refusal import assess_evidence

    judge = FakeJudge("should not be used")
    assessment = await assess_evidence("今年一等奖获奖人名单？", [], llm=judge)

    assert assessment.can_answer is False
    assert assessment.confidence == 1.0
    assert judge.calls == 0


@pytest.mark.asyncio
async def test_identical_question_and_evidence_reuse_stable_assessment(monkeypatch):
    import app.agent.refusal as refusal

    refusal._ASSESSMENT_CACHE.clear()
    judge = FakeJudge(
        '{"action":"clarify","confidence":0.9,"reason":"缺少年级",'
        '"relevant_chunk_ids":["SCH-010"],"clarification_question":"你是几年级？",'
        '"missing_fields":["年级"]}'
    )
    monkeypatch.setattr(refusal, "_get_judge_llm", lambda: judge)
    first = await refusal.assess_evidence("奖学金多少钱？", [candidate()])
    second = await refusal.assess_evidence("奖学金多少钱？", [candidate()])

    assert judge.calls == 1
    assert second == first


@pytest.mark.asyncio
async def test_judge_accepts_directly_supported_question():
    from app.agent.refusal import assess_evidence

    judge = FakeJudge(
        '{"can_answer": true, "confidence": 0.96, '
        '"reason": "金额和比例均有直接证据", "relevant_chunk_ids": ["SCH-010"]}'
    )
    assessment = await assess_evidence(
        "研二硕士二等学业奖学金每人多少、覆盖比例多少？",
        [candidate()],
        llm=judge,
    )

    assert assessment.can_answer is True
    assert assessment.relevant_chunk_ids == ("SCH-010",)
    assert assessment.confidence == pytest.approx(0.96)


@pytest.mark.asyncio
async def test_judge_refuses_when_evidence_lacks_requested_list():
    from app.agent.refusal import assess_evidence

    judge = FakeJudge(
        '```json\n{"can_answer": false, "confidence": 0.99, '
        '"reason": "资料只有奖项标准，没有获奖人名单", "relevant_chunk_ids": []}\n```'
    )
    assessment = await assess_evidence(
        "今年一等奖具体获奖人名单是什么？",
        [candidate()],
        llm=judge,
    )

    assert assessment.can_answer is False
    assert "没有获奖人名单" in assessment.reason


@pytest.mark.asyncio
async def test_judge_requests_clarification_for_missing_user_condition():
    from app.agent.refusal import assess_evidence

    judge = FakeJudge(
        '{"action": "clarify", "confidence": 0.94, "reason": "不同年级规则不同", '
        '"relevant_chunk_ids": ["SCH-010"], "clarification_question": '
        '"请问你是研一、研二还是研三？", "missing_fields": ["年级"]}'
    )
    assessment = await assess_evidence("奖学金多少钱？", [candidate()], llm=judge)

    assert assessment.action == "clarify"
    assert assessment.can_answer is False
    assert assessment.clarification_question == "请问你是研一、研二还是研三？"
    assert assessment.missing_fields == ("年级",)


@pytest.mark.asyncio
async def test_claiming_answerable_without_evidence_ids_is_rejected():
    from app.agent.refusal import assess_evidence

    judge = FakeJudge(
        '{"can_answer": true, "confidence": 0.8, '
        '"reason": "可以回答", "relevant_chunk_ids": ["UNKNOWN"]}'
    )
    assessment = await assess_evidence("问题", [candidate()], llm=judge)

    assert assessment.can_answer is False
    assert "未指定" in assessment.reason


@pytest.mark.asyncio
async def test_invalid_judge_output_fails_closed():
    from app.agent.refusal import assess_evidence

    assessment = await assess_evidence(
        "问题",
        [candidate()],
        llm=FakeJudge("不是 JSON"),
    )

    assert assessment.can_answer is False
    assert "安全拒答" in assessment.reason


def test_select_relevant_candidates_preserves_retrieval_order():
    from app.agent.refusal import EvidenceAssessment, select_relevant_candidates

    candidates = [candidate("A"), candidate("B"), candidate("C")]
    assessment = EvidenceAssessment(True, 0.9, "足够", ("C", "A"))

    selected = select_relevant_candidates(candidates, assessment)

    assert [item[0] for item in selected] == ["A", "C"]


@pytest.mark.asyncio
async def test_rag_chain_reports_missing_llm_configuration(monkeypatch):
    import app.agent.rag_chain as rag_chain

    class MissingLLMSettings:
        llm_configured = False

    monkeypatch.setattr(rag_chain, "settings", MissingLLMSettings())

    events = [event async for event in rag_chain.retrieve_and_generate("问题")]

    assert [event_type for event_type, _ in events] == ["error"]
    assert "LLM 未配置" in events[0][1]["message"]


@pytest.mark.asyncio
async def test_rag_chain_returns_refusal_without_calling_answer_llm(monkeypatch):
    import app.agent.rag_chain as rag_chain
    from app.agent.refusal import EvidenceAssessment

    async def fake_rewrite(question, history_messages=None):
        return [question]

    async def fake_search(query, top_k):
        return [candidate()]

    async def fake_assess(question, candidates):
        return EvidenceAssessment(False, 0.99, "资料没有获奖人名单")

    def forbidden_answer_llm(*args, **kwargs):
        raise AssertionError("拒答路径不应调用回答 LLM")

    monkeypatch.setattr(rag_chain, "rewrite_query", fake_rewrite)
    monkeypatch.setattr(rag_chain, "hybrid_search", fake_search)
    monkeypatch.setattr(rag_chain, "assess_evidence", fake_assess)
    monkeypatch.setattr(rag_chain, "_get_llm", forbidden_answer_llm)

    events = [
        event
        async for event in rag_chain.retrieve_and_generate("今年一等奖具体获奖人名单是什么？")
    ]

    assert [event_type for event_type, _ in events] == ["token", "metadata", "done"]
    assert events[1][1]["refused"] is True
    assert events[1][1]["citations_count"] == 0
    assert events[2][1]["citations"] == []


@pytest.mark.asyncio
async def test_rag_chain_returns_structured_clarification(monkeypatch):
    import app.agent.rag_chain as rag_chain
    from app.agent.refusal import EvidenceAssessment

    async def fake_rewrite(question, history_messages=None):
        return [question]

    async def fake_search(query, top_k):
        return [candidate()]

    async def fake_assess(question, candidates):
        return EvidenceAssessment(
            False, 0.94, "缺少年级", ("SCH-010",), "clarify",
            "请问你是研一、研二还是研三？", ("年级",),
        )

    monkeypatch.setattr(rag_chain, "rewrite_query", fake_rewrite)
    monkeypatch.setattr(rag_chain, "hybrid_search", fake_search)
    monkeypatch.setattr(rag_chain, "assess_evidence", fake_assess)

    events = [event async for event in rag_chain.retrieve_and_generate("奖学金多少钱？")]

    assert [event_type for event_type, _ in events] == ["token", "metadata", "done"]
    assert events[1][1]["action"] == "clarify"
    assert events[1][1]["refused"] is False
    assert events[1][1]["missing_fields"] == ["年级"]
    assert events[2][1]["clarification_question"] == "请问你是研一、研二还是研三？"


def test_contextual_question_combines_reply_after_clarification():
    from app.agent.rag_chain import _contextual_question

    history = [
        {"role": "user", "content": "电费补贴有多少？", "action": None},
        {"role": "assistant", "content": "请确认培养层次", "action": "clarify"},
        {"role": "user", "content": "我是硕士生", "action": None},
    ]
    combined = _contextual_question("我是硕士生", history)
    assert "电费补贴有多少" in combined
    assert "我是硕士生" in combined


@pytest.mark.asyncio
async def test_ask_endpoint_streams_and_persists_refusal(client, admin_token, monkeypatch):
    """拒答必须完整经过 FastAPI、SSE 和数据库，不能只在 Agent 层成立。"""
    import app.agent.rag_chain as rag_chain

    refusal_answer = "抱歉，现有资料没有个人账户或银行交易记录，无法查询到账流水号。"
    refusal_reason = "资料不含个人账户或银行交易记录"

    async def fake_retrieve_and_generate(**kwargs):
        yield "token", {"token": refusal_answer}
        yield "metadata", {
            "retrieval_count": 5,
            "rerank_count": 5,
            "query_variants": 1,
            "citations_count": 0,
            "refused": True,
            "refusal_reason": refusal_reason,
            "evidence_confidence": 0.99,
        }
        yield "done", {
            "answer": refusal_answer,
            "citations": [],
            "refused": True,
            "refusal_reason": refusal_reason,
            "evidence_confidence": 0.99,
        }

    monkeypatch.setattr(rag_chain, "retrieve_and_generate", fake_retrieve_and_generate)
    token, _ = admin_token
    headers = {"Authorization": f"Bearer {token}"}

    create_response = await client.post(
        "/api/v1/chat/conversations",
        json={"title": "拒答接口测试"},
        headers=headers,
    )
    assert create_response.status_code == 201
    conversation_id = create_response.json()["id"]

    response = await client.post(
        f"/api/v1/chat/conversations/{conversation_id}/ask",
        json={"question": "能查一下我的学业奖学金到账流水号吗？"},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    body = response.text
    assert "event: token" in body
    assert refusal_answer in body
    assert '"refused": true' in body
    assert '"citations_count": 0' in body
    assert refusal_reason in body

    messages_response = await client.get(
        f"/api/v1/chat/conversations/{conversation_id}/messages",
        headers=headers,
    )
    assert messages_response.status_code == 200
    messages = messages_response.json()["items"]
    assert [message["role"] for message in messages] == ["user", "assistant"]
    assert messages[1]["content"] == refusal_answer
    assert messages[1]["citations"] == "[]"
    assert messages[1]["refused"] is True
    assert messages[1]["refusal_reason"] == refusal_reason


@pytest.mark.asyncio
async def test_ask_endpoint_persists_clarification(client, admin_token, monkeypatch):
    import app.agent.rag_chain as rag_chain

    question = "请问你是硕士生还是博士生？"

    async def fake_retrieve_and_generate(**kwargs):
        yield "token", {"token": question}
        yield "metadata", {
            "action": "clarify", "refused": False, "citations_count": 0,
            "clarification_question": question, "missing_fields": ["培养层次"],
        }
        yield "done", {
            "answer": question, "citations": [], "action": "clarify", "refused": False,
            "clarification_question": question, "missing_fields": ["培养层次"],
        }

    monkeypatch.setattr(rag_chain, "retrieve_and_generate", fake_retrieve_and_generate)
    token, _ = admin_token
    headers = {"Authorization": f"Bearer {token}"}
    created = await client.post("/api/v1/chat/conversations", json={}, headers=headers)
    conversation_id = created.json()["id"]

    response = await client.post(
        f"/api/v1/chat/conversations/{conversation_id}/ask",
        json={"question": "毕业需要发表论文吗？"}, headers=headers,
    )
    assert '"action": "clarify"' in response.text

    history = await client.get(
        f"/api/v1/chat/conversations/{conversation_id}/messages", headers=headers,
    )
    assistant = history.json()["items"][1]
    assert assistant["action"] == "clarify"
    assert assistant["clarification_question"] == question
    assert assistant["missing_fields"] == ["培养层次"]
    assert assistant["refused"] is False
