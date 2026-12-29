"""Where the policy agent gets its answers from.

sample: a few stored answers, so the project runs offline and tests are repeatable.
live:   the deployed Policy Q&A Assistant (RAG over three policy documents).
"""

import os

import httpx

UNKNOWN = {"answer": "I don't know from these documents.", "citations": [], "found": False}

# Facts from the public IFFCO-Tokio policy wordings used by the Policy Q&A Assistant.
SAMPLES = [
    (
        "ambulance",
        "Ambulance charges are limited to 1% of the sum insured or Rs. 2,500, "
        "whichever is less, for each hospitalisation.",
        [{"file": "iffco_tokio_health_protector.pdf", "page": 15}],
    ),
    (
        "metal parts",
        "For a car between two and three years old, 15% depreciation applies to metal parts.",
        [{"file": "iffco_tokio_private_car_package_3yr.pdf", "page": 2}],
    ),
]


def sample_answer(question: str) -> dict:
    for keyword, answer, citations in SAMPLES:
        if keyword in question.lower():
            return {"answer": answer, "citations": citations, "found": True}
    return dict(UNKNOWN)


async def live_answer(question: str) -> dict:
    url = os.environ["POLICY_QA_URL"].rstrip("/") + "/ask"
    # The free server sleeps when idle, so the first answer can take over a minute.
    async with httpx.AsyncClient(timeout=100) as client:
        response = await client.post(url, json={"question": question})
        response.raise_for_status()
        body = response.json()
    return {
        "answer": body["answer"],
        "citations": body["citations"],
        "found": body["path"] != "refusal",
    }


async def get_answer(question: str) -> dict:
    if os.getenv("ANSWER_SOURCE", "sample") == "live":
        return await live_answer(question)
    return sample_answer(question)
