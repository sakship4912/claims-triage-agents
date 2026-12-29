"""Service 2: the REST API that takes claims and runs the graph."""

from uuid import uuid4

from fastapi import FastAPI, HTTPException
from langgraph.types import Command
from pydantic import BaseModel, Field

from claims_service.graph import build_graph
from claims_service.policy_client import ask_policy_agent


class Claim(BaseModel):
    policy_number: str = ""
    amount: float = 0
    question: str = ""
    days_since_incident: int | None = Field(default=None, ge=0)


class Review(BaseModel):
    approved: bool
    note: str = ""


def create_app(ask=ask_policy_agent) -> FastAPI:
    app = FastAPI(title="Claims Service")
    graph = build_graph(ask)

    def config(claim_id: str) -> dict:
        return {"configurable": {"thread_id": claim_id}}

    async def view(claim_id: str) -> dict:
        saved = await graph.aget_state(config(claim_id))
        if not saved.values:
            raise HTTPException(404, "claim not found")
        waiting = "human_review" in saved.next
        status = "waiting_for_review" if waiting else saved.values.get("status", "running")
        return {"claim_id": claim_id, **saved.values, "status": status}

    @app.post("/claims", status_code=201)
    async def create_claim(claim: Claim) -> dict:
        claim_id = uuid4().hex[:12]
        await graph.ainvoke(claim.model_dump(), config(claim_id))
        return await view(claim_id)

    @app.get("/claims/{claim_id}")
    async def get_claim(claim_id: str) -> dict:
        return await view(claim_id)

    @app.post("/claims/{claim_id}/review")
    async def review_claim(claim_id: str, review: Review) -> dict:
        if (await view(claim_id))["status"] != "waiting_for_review":
            raise HTTPException(409, "this claim is not waiting for a review")
        await graph.ainvoke(Command(resume=review.model_dump()), config(claim_id))
        return await view(claim_id)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    return app


app = create_app()
