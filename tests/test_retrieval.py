import pytest

from evalharness.golden import load_golden
from evalharness.kb import Chunk, load_kb
from evalharness.retrieval import BM25Retriever, tokenize


@pytest.fixture(scope="module")
def retriever():
    return BM25Retriever.from_kb(load_kb())


def test_tokenize_keeps_term_frequency():
    assert tokenize("notes notes and more Notes") == ["note", "note", "more", "note"]


@pytest.mark.parametrize("query, doc", [
    ("Will you sign a HIPAA BAA?", "security-and-compliance"),
    ("Can I get my money back on an annual plan?", "refund-policy"),
    ("What is the API rate limit?", "integrations-and-api"),
    ("Is there a Linux app?", "apps-and-offline"),
    ("Can I import from Evernote?", "onboarding-and-migration"),
])
def test_top_result_is_the_right_document(retriever, query, doc):
    assert retriever.search(query, k=1)[0].doc_id == doc


def test_k_limits_results_and_order_is_by_score(retriever):
    q = "storage limit"
    results = retriever.search(q, k=3)
    assert len(results) == 3
    scores = retriever.scores(q)
    ranked = [scores[retriever.chunks.index(c)] for c in results]
    assert ranked == sorted(ranked, reverse=True)


def test_no_match_returns_nothing(retriever):
    assert retriever.search("zebra xylophone", k=4) == []
    assert retriever.search("", k=4) == []


def test_rare_terms_outweigh_common_ones():
    chunks = [Chunk("a", "a#0", "A", "plan plan plan pricing"),
              Chunk("b", "b#0", "B", "plan with hipaa details"),
              Chunk("c", "c#0", "C", "unrelated words here")]
    r = BM25Retriever(chunks)
    assert r.search("hipaa plan", k=1)[0].doc_id == "b"


def test_empty_index_rejected():
    with pytest.raises(ValueError):
        BM25Retriever([])


def test_recall_at_4_on_golden_set_is_reasonable(retriever):
    """Sanity floor, not the official metric (that is milestone 9): for most
    answerable questions a gold source doc should be in the top 4 chunks."""
    cases = [c for c in load_golden() if not c.should_refuse]
    hits = sum(
        bool({ch.doc_id for ch in retriever.search(c.question, 4)} & set(c.source_docs))
        for c in cases
    )
    assert hits / len(cases) >= 0.85
