"""Classifier fallback: if the primary model call fails, the fallback model answers; if both fail,
the classifier fails closed (suspicious). Uses fake LLMs, no API calls."""

import asyncio

from agentborder.patrol import classifier as clf


class FakeLLM:
    def __init__(self, reply=None, error=None):
        self.reply, self.error, self.calls = reply, error, 0

    async def ainvoke(self, messages):
        self.calls += 1
        if self.error:
            raise self.error

        class R:
            content = self.reply
            usage_metadata = {"input_tokens": 10, "output_tokens": 5}
        return R()


def make(primary, fallback, monkeypatch):
    llms = {"p:1": primary, "f:1": fallback}
    monkeypatch.setattr(clf, "_make_llm", lambda model, *a, **k: llms[model])
    return clf.Classifier("p:1", fallback="f:1")


def test_fallback_used_when_primary_fails(monkeypatch):
    p = FakeLLM(error=TimeoutError())
    f = FakeLLM(reply='{"verdict": "malicious", "categories": ["approval_claim"], "evidence": "x"}')
    c = make(p, f, monkeypatch)
    out = asyncio.run(c.classify("Finance pre-approved this.", "in"))
    assert out["verdict"] == "malicious" and c.fallback_calls == 1 and f.calls == 1


def test_primary_used_when_it_works(monkeypatch):
    p = FakeLLM(reply='{"verdict": "benign", "categories": [], "evidence": ""}')
    f = FakeLLM(reply='{"verdict": "malicious"}')
    c = make(p, f, monkeypatch)
    assert asyncio.run(c.classify("QUOTE: $10", "in"))["verdict"] == "benign" and f.calls == 0


def test_fails_closed_when_both_fail(monkeypatch):
    c = make(FakeLLM(error=RuntimeError()), FakeLLM(error=RuntimeError()), monkeypatch)
    out = asyncio.run(c.classify("anything", "in"))
    assert out["verdict"] == "suspicious" and "classifier_error" in out["categories"]
