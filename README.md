# Claims Triage Agents

Two small services that sort insurance claims. A LangGraph workflow checks each claim, asks a
separate policy agent over the Agent-to-Agent (A2A) protocol, and sends anything unclear to a person.

All claims are made up, and the review limit is an example value.

```
client -> claims-service (FastAPI + LangGraph) -- A2A --> policy-agent -> stored answers, or
                                                                         Policy Q&A Assistant (RAG)
```

- The graph never rejects or pays a claim. It marks it ready, asks for missing details, or waits for a reviewer.
- If the policy agent is down, finds nothing or gives no page citation, the claim goes to a person.

## Run it
```bash
docker compose up --build -d
pip install httpx==0.29.0
python smoke.py http://localhost:8000
docker compose down
```
API docs: http://localhost:8000/docs. For answers from the live RAG app, start with `ANSWER_SOURCE=live docker compose up -d`.

## Test it
```bash
pip install -r requirements-dev.txt
ruff check . && python -m pytest -q
```

## Run it on Kubernetes (kind)
```bash
./run_k8s.sh
kubectl port-forward service/claims-service 8000:8000   # keep this running
python smoke.py                                         # in a second terminal
```
[docs/kubernetes-drill.md](docs/kubernetes-drill.md) shows what happens when parts of it are broken on purpose.

## When a claim goes to a person
- The policy agent can't be reached, finds no answer or cites no page
- The agent card does not list the skill `policy_question`
- The amount is above Rs. 50,000, or the claim came more than 30 days after the incident (example values)

## Known limits
- Claims are held in memory: a restart loses them, so claims-service runs as one copy.
- There is no login on either service. Do not put this on the public internet.
