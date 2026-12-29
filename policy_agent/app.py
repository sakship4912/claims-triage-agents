"""Service 1: an agent that answers policy questions over the A2A protocol."""

import logging
import os

from a2a.helpers import get_message_text, new_data_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill
from fastapi import FastAPI

from policy_agent.answers import UNKNOWN, get_answer

log = logging.getLogger("policy_agent")


class PolicyExecutor(AgentExecutor):
    """The SDK calls execute() for every message another agent sends."""

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        question = get_message_text(context.message)
        try:
            result = await get_answer(question)
        except Exception:
            # Report "not found" so the claim goes to a person instead of crashing.
            log.exception("could not get a policy answer")
            result = {**UNKNOWN, "answer": "The policy lookup failed."}
        await event_queue.enqueue_event(new_data_message(result, context_id=context.context_id))

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise NotImplementedError("answers are immediate, so there is nothing to cancel")


def agent_card() -> AgentCard:
    """The public description other agents read before they call this one."""
    url = os.getenv("PUBLIC_URL", "http://localhost:8001").rstrip("/") + "/a2a"
    return AgentCard(
        name="Policy Agent",
        description="Answers questions about insurance policy wording, with page citations.",
        version="1.0.0",
        supported_interfaces=[
            AgentInterface(url=url, protocol_binding="JSONRPC", protocol_version="1.0")
        ],
        capabilities=AgentCapabilities(streaming=False),
        default_input_modes=["text/plain"],
        default_output_modes=["application/json"],
        skills=[
            AgentSkill(
                id="policy_question",
                name="Answer a policy question",
                description="Finds what a policy says and cites the page.",
                tags=["insurance", "policy"],
                examples=["What is the limit on ambulance charges?"],
            )
        ],
    )


def create_app() -> FastAPI:
    app = FastAPI(title="Policy Agent")
    card = agent_card()
    handler = DefaultRequestHandler(
        agent_executor=PolicyExecutor(), task_store=InMemoryTaskStore(), agent_card=card
    )
    app.router.routes.extend(create_agent_card_routes(card))
    app.router.routes.extend(create_jsonrpc_routes(handler, rpc_url="/a2a"))

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "answer_source": os.getenv("ANSWER_SOURCE", "sample")}

    return app


app = create_app()
