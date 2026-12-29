"""The claim workflow as a LangGraph graph.

check_details -> ask_policy -> assess -> finish
      |                          |
      v                          v
 request_info               human_review -> finish

The graph sorts claims. It never rejects or pays one: anything unclear goes to a person.
"""

import logging
from collections.abc import Awaitable, Callable
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

log = logging.getLogger("claims_service")

# Example values, not a real insurer's rules.
REVIEW_LIMIT = 50_000  # rupees
LATE_AFTER_DAYS = 30


class ClaimState(TypedDict, total=False):
    policy_number: str
    amount: float
    question: str
    days_since_incident: int | None
    missing: list[str]
    policy: dict
    reasons: list[str]
    review: dict
    status: str


def check_details(state: ClaimState) -> dict:
    missing = [f for f in ("policy_number", "question") if not state.get(f, "").strip()]
    if state.get("amount", 0) <= 0:
        missing.append("amount")
    if state.get("days_since_incident") is None:
        missing.append("days_since_incident")
    return {"missing": missing}


def request_info(state: ClaimState) -> dict:
    return {"status": "needs_information"}


def assess(state: ClaimState) -> dict:
    reasons = []
    if not state["policy"]["found"]:
        reasons.append("the policy agent found no answer")
    elif not state["policy"]["citations"]:
        reasons.append("the policy answer has no page citation")
    if state["amount"] > REVIEW_LIMIT:
        reasons.append(f"the amount is above Rs. {REVIEW_LIMIT:,}")
    if state["days_since_incident"] > LATE_AFTER_DAYS:
        reasons.append("reported late")
    return {"reasons": reasons}


def human_review(state: ClaimState) -> dict:
    # interrupt() saves the state and stops. It returns once a reviewer replies.
    return {"review": interrupt({"reasons": state["reasons"]})}


def finish(state: ClaimState) -> dict:
    review = state.get("review")
    if review and not review["approved"]:
        return {"status": "returned_by_reviewer"}
    return {"status": "ready_for_processing"}


def build_graph(ask_policy_agent: Callable[[str], Awaitable[dict]]):
    async def ask_policy(state: ClaimState) -> dict:
        try:
            return {"policy": await ask_policy_agent(state["question"])}
        except Exception:
            log.exception("policy agent call failed")
            answer = "The policy agent could not be reached."
            return {"policy": {"answer": answer, "citations": [], "found": False}}

    graph = StateGraph(ClaimState)
    for node in (check_details, request_info, ask_policy, assess, human_review, finish):
        graph.add_node(node.__name__, node)

    graph.add_edge(START, "check_details")
    graph.add_conditional_edges(
        "check_details",
        lambda s: "request_info" if s["missing"] else "ask_policy",
        ["request_info", "ask_policy"],
    )
    graph.add_edge("request_info", END)
    graph.add_edge("ask_policy", "assess")
    graph.add_conditional_edges(
        "assess",
        lambda s: "human_review" if s["reasons"] else "finish",
        ["human_review", "finish"],
    )
    graph.add_edge("human_review", "finish")
    graph.add_edge("finish", END)
    # In-memory state is lost on restart, so run only one copy of this service.
    return graph.compile(checkpointer=InMemorySaver())
