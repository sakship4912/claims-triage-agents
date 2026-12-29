"""The real A2A client talks to the real A2A server, without opening a network port."""

import asyncio

import httpx
import pytest

from claims_service import policy_client
from claims_service.policy_client import ask_policy_agent
from policy_agent import app as policy_app


def in_process_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=policy_app.app))


def ask(question: str) -> dict:
    return asyncio.run(ask_policy_agent(question, in_process_client()))


def test_known_question_returns_a_cited_answer():
    result = ask("What is the limit on ambulance charges?")
    assert result["found"] is True
    assert "2,500" in result["answer"]
    assert str(result["citations"][0]["page"]) == "15"


def test_unknown_question_is_reported_as_not_found():
    result = ask("Does the policy cover space travel?")
    assert result["found"] is False
    assert result["citations"] == []


def test_failed_lookup_is_reported_as_not_found(monkeypatch):
    async def broken(question):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(policy_app, "get_answer", broken)
    assert ask("What is the limit on ambulance charges?")["found"] is False


def test_agent_without_the_skill_is_not_asked(monkeypatch):
    monkeypatch.setattr(policy_client, "REQUIRED_SKILL", "something_else")
    with pytest.raises(RuntimeError, match="does not offer"):
        ask("What is the limit on ambulance charges?")


def test_agent_card_describes_the_skill():
    async def fetch():
        async with in_process_client() as http:
            return await http.get("http://localhost:8001/.well-known/agent-card.json")

    card = asyncio.run(fetch()).json()
    assert card["name"] == "Policy Agent"
    assert card["skills"][0]["id"] == "policy_question"


@pytest.mark.parametrize("path, found", [("rag", True), ("tool", True), ("refusal", False)])
def test_live_answers_are_converted(monkeypatch, path, found):
    from policy_agent import answers

    real_client = httpx.AsyncClient
    reply = {"answer": "text", "citations": [], "path": path}
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=reply))
    monkeypatch.setenv("POLICY_QA_URL", "http://policy-qa.test")
    monkeypatch.setattr(
        answers.httpx, "AsyncClient", lambda **kw: real_client(transport=transport, **kw)
    )
    assert asyncio.run(answers.live_answer("q"))["found"] is found
