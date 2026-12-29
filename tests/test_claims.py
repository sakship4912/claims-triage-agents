"""Claims API and graph, with a stand-in for the policy agent."""

import pytest
from fastapi.testclient import TestClient

from claims_service.app import create_app

CITED = {"answer": "Covered.", "citations": [{"file": "a.pdf", "page": 1}], "found": True}
CLAIM = {
    "policy_number": "P-1",
    "amount": 2000,
    "question": "Is this covered?",
    "days_since_incident": 3,
}


def client_with(policy=None, error=None) -> TestClient:
    async def ask(question):
        if error:
            raise error
        return policy

    return TestClient(create_app(ask))


def test_clear_claim_needs_no_review():
    response = client_with(CITED).post("/claims", json=CLAIM)
    assert response.status_code == 201
    assert response.json()["status"] == "ready_for_processing"


@pytest.mark.parametrize(
    "change, missing",
    [
        ({"policy_number": " "}, "policy_number"),
        ({"question": ""}, "question"),
        ({"amount": 0}, "amount"),
        ({"days_since_incident": None}, "days_since_incident"),
    ],
)
def test_incomplete_claim_asks_for_information(change, missing):
    body = client_with(CITED).post("/claims", json=CLAIM | change).json()
    assert body["status"] == "needs_information"
    assert body["missing"] == [missing]
    assert "policy" not in body  # the policy agent was never called


@pytest.mark.parametrize(
    "amount, status", [(50_000, "ready_for_processing"), (50_001, "waiting_for_review")]
)
def test_review_limit(amount, status):
    body = client_with(CITED).post("/claims", json=CLAIM | {"amount": amount}).json()
    assert body["status"] == status


@pytest.mark.parametrize("days, reasons", [(30, []), (31, ["reported late"])])
def test_late_claim_goes_to_a_person(days, reasons):
    body = client_with(CITED).post("/claims", json=CLAIM | {"days_since_incident": days}).json()
    assert body["reasons"] == reasons
    assert body["status"] == ("waiting_for_review" if reasons else "ready_for_processing")


def test_negative_days_are_rejected():
    response = client_with(CITED).post("/claims", json=CLAIM | {"days_since_incident": -1})
    assert response.status_code == 422


def test_answer_without_a_citation_goes_to_a_person():
    body = client_with(CITED | {"citations": []}).post("/claims", json=CLAIM).json()
    assert body["reasons"] == ["the policy answer has no page citation"]


def test_unreachable_policy_agent_goes_to_a_person():
    body = client_with(error=RuntimeError("down")).post("/claims", json=CLAIM).json()
    assert body["status"] == "waiting_for_review"


@pytest.mark.parametrize(
    "approved, status", [(True, "ready_for_processing"), (False, "returned_by_reviewer")]
)
def test_reviewer_decides(approved, status):
    client = client_with(CITED)
    claim_id = client.post("/claims", json=CLAIM | {"amount": 90_000}).json()["claim_id"]
    review = {"approved": approved, "note": "checked"}
    body = client.post(f"/claims/{claim_id}/review", json=review).json()
    assert body["status"] == status
    assert body["review"] == review
    assert client.get(f"/claims/{claim_id}").json() == body
    assert client.post(f"/claims/{claim_id}/review", json=review).status_code == 409


def test_unknown_claim_is_404():
    assert client_with(CITED).get("/claims/nope").status_code == 404
