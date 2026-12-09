"""RAG 流水线单元测试 — 文档加载、文本分块（无需外部 API）"""

import os
import pytest


class TestDocumentLoader:
    """文档加载器测试"""

    def test_load_text_file(self, tmp_path):
        """加载 TXT 文件"""
        from app.rag.document_loader import load_document

        file_path = tmp_path / "test.txt"
        file_path.write_text("这是测试文档内容。\n包含多行文本。", encoding="utf-8")

        docs = load_document(str(file_path), "txt")
        assert len(docs) == 1
        assert "测试文档" in docs[0].page_content
        assert docs[0].metadata["file_type"] == "txt"

    def test_load_markdown_file(self, tmp_path):
        """加载 Markdown 文件"""
        from app.rag.document_loader import load_document

        file_path = tmp_path / "test.md"
        file_path.write_text("# 标题\n这是 **Markdown** 内容。", encoding="utf-8")

        docs = load_document(str(file_path), "md")
        assert len(docs) == 1
        assert "# 标题" in docs[0].page_content
        assert docs[0].metadata["file_type"] == "md"

    def test_load_csv_file(self, tmp_path):
        """加载 CSV 文件"""
        from app.rag.document_loader import load_document

        file_path = tmp_path / "test.csv"
        file_path.write_text("商品,价格,库存\n手机A,2999,100\n手机B,3999,50", encoding="utf-8")

        docs = load_document(str(file_path), "csv")
        assert len(docs) == 2  # 两行数据（不含表头）
        assert "手机A" in docs[0].page_content
        assert "2999" in docs[0].page_content

    def test_load_empty_file(self, tmp_path):
        """加载空文件"""
        from app.rag.document_loader import load_document

        file_path = tmp_path / "empty.txt"
        file_path.write_text("", encoding="utf-8")

        docs = load_document(str(file_path), "txt")
        assert len(docs) == 0  # 空文件返回空列表

    def test_load_nonexistent_file(self):
        """加载不存在的文件"""
        from app.rag.document_loader import load_document

        with pytest.raises(Exception):
            load_document("/nonexistent/file.pdf", "pdf")

    def test_unsupported_file_type(self, tmp_path):
        """不支持的文件类型"""
        from app.rag.document_loader import load_document

        file_path = tmp_path / "test.xyz"
        file_path.write_text("test", encoding="utf-8")

        with pytest.raises(ValueError, match="不支持的文件类型"):
            load_document(str(file_path), "xyz")


class TestTextSplitter:
    """中文文本分块器测试"""

    def test_split_short_text(self):
        """短文本不分块"""
        from app.rag.text_splitter import split_documents
        from langchain_core.documents import Document

        doc = Document(page_content="这是一段短文本。", metadata={"source": "test.txt"})
        chunks = split_documents([doc])

        assert len(chunks) == 1
        assert chunks[0].metadata["source"] == "test.txt"
        assert "chunk_index" in chunks[0].metadata

    def test_split_long_text(self):
        """长文本被拆分"""
        from app.rag.text_splitter import split_documents
        from langchain_core.documents import Document

        # 构造一段超过 chunk_size 的中文文本
        long_text = "这是测试内容。" * 200  # ~1200 字符
        doc = Document(page_content=long_text, metadata={"source": "long.txt"})
        chunks = split_documents([doc])

        assert len(chunks) > 1  # 应该被拆分成多个块
        # 每个块不应该超过 chunk_size + overlap
        for chunk in chunks:
            assert len(chunk.page_content) <= 800 + 200  # 留一些余量

    def test_split_preserves_metadata(self):
        """分块后保留原始元数据"""
        from app.rag.text_splitter import split_documents
        from langchain_core.documents import Document

        doc = Document(
            page_content="测试文本。" * 300,
            metadata={"source": "test.pdf", "page": 1},
        )
        chunks = split_documents([doc])

        for chunk in chunks:
            assert chunk.metadata["source"] == "test.pdf"
            assert chunk.metadata["page"] == 1
            assert "chunk_index" in chunk.metadata
            assert "char_count" in chunk.metadata

    def test_chinese_separators_config(self):
        """中文分隔符配置存在"""
        from app.rag.text_splitter import CHINESE_SEPARATORS

        assert "。" in CHINESE_SEPARATORS
        assert "；" in CHINESE_SEPARATORS
        assert "，" in CHINESE_SEPARATORS
        assert "？" in CHINESE_SEPARATORS
        assert "！" in CHINESE_SEPARATORS

    def test_split_multiple_documents(self):
        """多个文档同时分块"""
        from app.rag.text_splitter import split_documents
        from langchain_core.documents import Document

        docs = [
            Document(page_content="文档一。" * 200, metadata={"source": "a.txt"}),
            Document(page_content="文档二。" * 200, metadata={"source": "b.txt"}),
        ]
        chunks = split_documents(docs)
        assert len(chunks) >= 2  # 两个文档至少各产生一个 chunk


class TestContextAssembler:
    """上下文组装器测试"""

    def test_assemble_basic_context(self):
        from app.agent.context_assembler import assemble_context

        candidates = [
            ("chunk-1", "支持7天无理由退货。", {"source": "faq.pdf", "page": 1}, 0.95),
            ("chunk-2", "退款1-3个工作日到账。", {"source": "faq.pdf", "page": 2}, 0.88),
        ]

        prompt, citations = assemble_context(candidates)

        assert "[1]" in prompt
        assert "[2]" in prompt
        assert "faq.pdf" in prompt
        assert len(citations) == 2
        assert citations[0]["chunk_id"] == "chunk-1"
        assert citations[0]["score"] == 0.95

    def test_assemble_empty_context(self):
        from app.agent.context_assembler import assemble_context

        prompt, citations = assemble_context([])
        assert "{question}" in prompt  # 问题占位符保留
        assert "（无历史对话）" in prompt
        assert len(citations) == 0

    def test_assemble_with_history(self):
        from app.agent.context_assembler import assemble_context

        candidates = [("c1", "测试内容。", {"source": "f.pdf"}, 0.9)]
        history = [
            {"role": "user", "content": "退货怎么操作？"},
            {"role": "assistant", "content": "在订单页申请退款即可。"},
        ]

        prompt, citations = assemble_context(candidates, history)
        assert "退货怎么操作" in prompt
        assert "在订单页申请退款即可" in prompt


class TestHybridRetriever:
    """混合检索 RRF 融合算法测试"""

    def test_rrf_fusion_basic(self):
        from app.rag.retriever import _rrf_fusion

        vector_results = [
            ("a", "content a", {}, 0.9),
            ("b", "content b", {}, 0.7),
        ]
        bm25_results = [
            ("b", "content b", {}, 12.0),  # b 在两个结果中都出现
            ("c", "content c", {}, 8.0),
        ]

        merged = _rrf_fusion(vector_results, bm25_results)
        # b 应该排在最前面（两个列表都有）
        assert merged[0][0] == "b"
        # 总共 3 个唯一结果
        assert len(merged) == 3

    def test_rrf_fusion_empty_inputs(self):
        from app.rag.retriever import _rrf_fusion

        assert _rrf_fusion([], []) == []
        merged = _rrf_fusion([("a", "c", {}, 0.9)], [])
        assert len(merged) == 1

    @pytest.mark.asyncio
    async def test_hybrid_falls_back_to_sparse(self, monkeypatch):
        import app.rag.retriever as retriever

        async def broken_dense(*args, **kwargs):
            raise ConnectionError("Ollama unavailable")

        async def working_sparse(*args, **kwargs):
            return [("SCH-010", "奖学金标准", {}, 12.0)]

        monkeypatch.setattr(retriever, "dense_search", broken_dense)
        monkeypatch.setattr(retriever, "sparse_search", working_sparse)

        hits = await retriever.hybrid_search("奖学金", top_k=5)

        assert [hit.chunk_id for hit in hits] == ["SCH-010"]

    @pytest.mark.asyncio
    async def test_hybrid_falls_back_to_dense(self, monkeypatch):
        import app.rag.retriever as retriever

        async def working_dense(*args, **kwargs):
            return [("DEG-007", "学位申请", {}, 0.8)]

        async def broken_sparse(*args, **kwargs):
            raise ValueError("corpus unavailable")

        monkeypatch.setattr(retriever, "dense_search", working_dense)
        monkeypatch.setattr(retriever, "sparse_search", broken_sparse)

        hits = await retriever.hybrid_search("学位", top_k=5)

        assert [hit.chunk_id for hit in hits] == ["DEG-007"]

    @pytest.mark.asyncio
    async def test_hybrid_reports_when_both_routes_fail(self, monkeypatch):
        import app.rag.retriever as retriever

        async def broken(*args, **kwargs):
            raise ConnectionError("unavailable")

        monkeypatch.setattr(retriever, "dense_search", broken)
        monkeypatch.setattr(retriever, "sparse_search", broken)

        with pytest.raises(RuntimeError, match="稠密和稀疏检索均不可用"):
            await retriever.hybrid_search("问题", top_k=5)


class TestQueryRewriter:
    def test_deterministic_variants_cover_known_domain_terms(self):
        from app.agent.query_rewriter import deterministic_variants

        weights = deterministic_variants("研二综测各项权重是多少？")
        tickets = deterministic_variants("票找不到了要补什么？")

        assert any("M2" in item and "M5" in item for item in weights)
        assert any("增值税发票" in item and "差旅交通票据" in item for item in tickets)

    @pytest.mark.asyncio
    async def test_original_question_is_always_preserved(self, monkeypatch):
        from types import SimpleNamespace
        import app.agent.query_rewriter as rewriter

        class FakeLLM:
            async def ainvoke(self, messages):
                return SimpleNamespace(content='{"variants": ["正式改写", "正式改写", ""]}')

        monkeypatch.setattr(rewriter, "_get_llm", lambda: FakeLLM())

        variants = await rewriter.rewrite_query("原始问题")

        assert variants == ["原始问题", "正式改写"]

    @pytest.mark.asyncio
    async def test_repeated_query_uses_cached_variants(self, monkeypatch):
        from types import SimpleNamespace
        import app.agent.query_rewriter as rewriter

        rewriter._QUERY_CACHE.clear()

        class CountingLLM:
            calls = 0

            async def ainvoke(self, messages):
                self.calls += 1
                return SimpleNamespace(content='{"variants": ["稳定改写"]}')

        llm = CountingLLM()
        monkeypatch.setattr(rewriter, "_get_llm", lambda: llm)
        first = await rewriter.rewrite_query("重复问题")
        second = await rewriter.rewrite_query("重复问题")

        assert first == second == ["重复问题", "稳定改写"]
        assert llm.calls == 1

    def test_prompt_uses_graduate_affairs_domain(self):
        from app.agent.query_rewriter import QUERY_REWRITE_SYSTEM

        assert "研究生规章" in QUERY_REWRITE_SYSTEM
        assert "电商" not in QUERY_REWRITE_SYSTEM

    @pytest.mark.asyncio
    async def test_llm_construction_failure_falls_back_to_original(self, monkeypatch):
        import app.agent.query_rewriter as rewriter

        rewriter._QUERY_CACHE.clear()

        def broken_llm():
            raise ValueError("LLM 未配置")

        monkeypatch.setattr(rewriter, "_get_llm", broken_llm)

        assert await rewriter.rewrite_query("原始问题") == ["原始问题"]

    @pytest.mark.asyncio
    async def test_llm_failure_keeps_deterministic_domain_variant(self, monkeypatch):
        import app.agent.query_rewriter as rewriter

        rewriter._QUERY_CACHE.clear()
        monkeypatch.setattr(rewriter, "_get_llm", lambda: (_ for _ in ()).throw(ValueError("down")))

        variants = await rewriter.rewrite_query("研二综测各项权重是多少？")

        assert variants[0] == "研二综测各项权重是多少？"
        assert any("M2" in item and "M5" in item for item in variants[1:])
