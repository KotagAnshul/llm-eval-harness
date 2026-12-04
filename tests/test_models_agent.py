import pytest

from evalharness.agent import Agent
from evalharness.kb import Chunk, load_kb
from evalharness.models import REFUSAL_TEXT, MockBackend, ModelBackend, get_backend
from evalharness.textmatch import keywords
from evalharness.prompts import get_prompt


class FixedRetriever:
    def __init__(self, chunks):
        self.chunks = chunks
        self.calls = []

    def search(self, query, k):
        self.calls.append((query, k))
        return self.chunks[:k]


@pytest.fixture(scope="module")
def pricing_chunks():
    return list(load_kb()["plans-and-pricing"].chunks)


def test_mock_satisfies_protocol():
    assert isinstance(get_backend("mock"), ModelBackend)
    with pytest.raises(ValueError):
        get_backend("gpt-17")


def test_unknown_prompt_version():
    with pytest.raises(ValueError):
        get_prompt("v99")


def test_mock_is_deterministic():
    b = MockBackend()
    a1 = b.complete("sys", "QUESTION: Do you have a Jira integration?")
    a2 = b.complete("sys", "QUESTION: Do you have a Jira integration?")
    assert a1 == a2


def test_no_rag_v1_fabricates_and_v2_refuses():
    q = "Do you have a Jira integration?"
    v1 = Agent(MockBackend(), get_prompt("v1")).answer(q)
    v2 = Agent(MockBackend(), get_prompt("v2")).answer(q)
    assert v1.answer != REFUSAL_TEXT and v1.retrieved == ()
    assert v2.answer == REFUSAL_TEXT


def test_rag_answers_from_best_matching_source(pricing_chunks):
    agent = Agent(MockBackend(), get_prompt("v2"), FixedRetriever(pricing_chunks), k=5)
    resp = agent.answer("What is the minimum number of seats on the Team plan?")
    assert "Minimum of 3 seats" in resp.answer
    assert resp.retrieved_doc_ids == ["plans-and-pricing"]
    assert agent.kind == "rag"


def test_rag_strict_refuses_when_sources_irrelevant(pricing_chunks):
    agent = Agent(MockBackend(), get_prompt("v2"), FixedRetriever(pricing_chunks))
    assert agent.answer("Is there an Apple Watch app?").answer == REFUSAL_TEXT


def test_rag_lenient_answers_anyway_when_sources_irrelevant(pricing_chunks):
    agent = Agent(MockBackend(), get_prompt("v1"), FixedRetriever(pricing_chunks))
    assert agent.answer("Is there an Apple Watch app?").answer != REFUSAL_TEXT


def test_retriever_receives_k(pricing_chunks):
    r = FixedRetriever(pricing_chunks)
    Agent(MockBackend(), get_prompt("v1"), r, k=2).answer("price?")
    assert r.calls == [("price?", 2)]


def test_prompt_render_numbers_sources():
    c = Chunk("d", "d#0", "H", "Doc - H\nbody text")
    user = get_prompt("v1").render_user("q?", [c, c])
    assert "SOURCES:\n[1] Doc - H\nbody text" in user
    assert "[2] Doc - H" in user and user.endswith("QUESTION: q?")


def test_simulated_latency_grows_with_prompt():
    b = MockBackend()
    short = b.complete("s", "QUESTION: hi")
    long = b.complete("s", "SOURCES:\n[1] x\n" + "word " * 2000 + "\nQUESTION: hi")
    assert 0 < short.latency_s < long.latency_s
    assert long.input_tokens > short.input_tokens


def test_keywords_drop_stopwords_and_stem():
    assert keywords("How many notebooks are there?") == {"notebook"}
