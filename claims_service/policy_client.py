"""Calls the policy agent over A2A."""

import os

import httpx
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import get_data_parts, new_text_message
from a2a.types import Role, SendMessageRequest

REQUIRED_SKILL = "policy_question"


async def ask_policy_agent(question: str, http: httpx.AsyncClient | None = None) -> dict:
    url = os.getenv("POLICY_AGENT_URL", "http://localhost:8001")
    http = http or httpx.AsyncClient(timeout=110)
    async with http:
        # Read the agent card first, and stop if this agent can't do what we need.
        card = await A2ACardResolver(http, url).get_agent_card()
        if REQUIRED_SKILL not in [skill.id for skill in card.skills]:
            raise RuntimeError(f"{card.name} does not offer the skill {REQUIRED_SKILL}")
        client = await create_client(card, ClientConfig(streaming=False, httpx_client=http))
        request = SendMessageRequest(message=new_text_message(question, role=Role.ROLE_USER))
        async for event in client.send_message(request):
            if event.HasField("message"):
                result = get_data_parts(event.message.parts)[0]
                for citation in result["citations"]:
                    citation["page"] = int(citation["page"])  # A2A sends numbers as decimals
                return result
    raise RuntimeError("the policy agent sent no answer")
