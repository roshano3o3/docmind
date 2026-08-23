"""Tests for the FastAPI guardrails: question-length validation, per-IP rate
limiting, and the daily request cap. The agent/retrieval functions are mocked
throughout -- these tests must never make a real Claude API call.
"""

from fastapi.testclient import TestClient

import docmind.api.main as main_module


def _patch_agent(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "run_agent",
        lambda question: {
            "answer": "mock answer",
            "citations": [],
            "trace": ["retrieve"],
            "low_confidence": False,
            "rewrite_count": 0,
            "final_query": question,
        },
    )
    monkeypatch.setattr(main_module, "hybrid_search_with_scores", lambda query, k: [])


def _reset_limits(monkeypatch):
    main_module.limiter.reset()
    monkeypatch.setitem(main_module._daily_counter, "count", 0)


def test_question_over_max_length_is_rejected(monkeypatch):
    _patch_agent(monkeypatch)
    _reset_limits(monkeypatch)
    client = TestClient(main_module.app)

    response = client.post("/ask", json={"question": "a" * (main_module.MAX_QUESTION_LENGTH + 1)})

    assert response.status_code == 422


def test_question_at_max_length_is_accepted(monkeypatch):
    _patch_agent(monkeypatch)
    _reset_limits(monkeypatch)
    client = TestClient(main_module.app)

    response = client.post("/ask", json={"question": "a" * main_module.MAX_QUESTION_LENGTH})

    assert response.status_code == 200


def test_rate_limit_returns_429_after_ten_requests_per_hour(monkeypatch):
    _patch_agent(monkeypatch)
    _reset_limits(monkeypatch)
    client = TestClient(main_module.app)

    for _ in range(10):
        response = client.post("/ask", json={"question": "what is RAG"})
        assert response.status_code == 200

    response = client.post("/ask", json={"question": "what is RAG"})

    assert response.status_code == 429
    body = response.json()
    assert body["error"] == "rate_limit_exceeded"
    assert "hour" in body["message"]


def test_daily_cap_returns_503_when_exceeded(monkeypatch):
    _patch_agent(monkeypatch)
    _reset_limits(monkeypatch)
    monkeypatch.setattr(main_module.settings, "daily_request_cap", 2)
    client = TestClient(main_module.app)

    assert client.post("/ask", json={"question": "q1"}).status_code == 200
    assert client.post("/ask", json={"question": "q2"}).status_code == 200

    response = client.post("/ask", json={"question": "q3"})

    assert response.status_code == 503
    assert "cap" in response.json()["detail"].lower()


def test_cors_allows_configured_origin(monkeypatch):
    _patch_agent(monkeypatch)
    _reset_limits(monkeypatch)
    client = TestClient(main_module.app)

    response = client.get("/health", headers={"Origin": "http://localhost:3000"})

    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_cors_blocks_unlisted_origin(monkeypatch):
    _patch_agent(monkeypatch)
    _reset_limits(monkeypatch)
    client = TestClient(main_module.app)

    response = client.get("/health", headers={"Origin": "http://evil.example.com"})

    assert "access-control-allow-origin" not in response.headers
