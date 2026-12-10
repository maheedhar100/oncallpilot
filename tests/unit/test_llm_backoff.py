from app import llm


def test_retry_after_parsing():
    assert llm.retry_after_s("... Please try again in 8m20.256s. Need more") == 500.256
    assert llm.retry_after_s("try again in 1.5s") == 1.5
    assert llm.retry_after_s("try again in 1h2m3s") == 3723
    assert llm.retry_after_s("some other error") is None
    assert llm.is_rate_limited("Error code: 429 - rate_limit_exceeded") and not llm.is_rate_limited("500 server error")


def test_long_rate_limit_falls_back_immediately_and_short_one_retries(monkeypatch):
    class Boom:
        def __init__(self, msg): self.msg, self.n = msg, 0
        def invoke(self, _):
            self.n += 1
            raise RuntimeError(self.msg)

    slept = []
    monkeypatch.setattr(llm.time, "sleep", lambda s: slept.append(s))
    monkeypatch.setattr(llm, "is_fake", lambda: False)
    long_ = Boom("429 rate limit ... try again in 8m20s")
    monkeypatch.setattr(llm, "_get", lambda: long_)
    out, meta = llm.complete("s", "p", "FALLBACK")
    assert out == "FALLBACK" and meta["llm"] == "error" and meta["rate_limited"] and long_.n == 1 and slept == []
    short = Boom("429 rate limit ... try again in 2s")
    monkeypatch.setattr(llm, "_get", lambda: short)
    out, meta = llm.complete("s", "p", "FALLBACK")
    assert short.n == 4 and slept == [2.5, 2.5, 2.5] and meta["llm"] == "error"
