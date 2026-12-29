# One file builds both services: docker build --target policy-agent (or claims-service)
FROM python:3.13-slim AS base
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Run as a normal user, not root.
RUN useradd --uid 10001 app
USER 10001

FROM base AS policy-agent
COPY policy_agent policy_agent
EXPOSE 8001
CMD ["uvicorn", "policy_agent.app:app", "--host", "0.0.0.0", "--port", "8001"]

FROM base AS claims-service
COPY claims_service claims_service
EXPOSE 8000
CMD ["uvicorn", "claims_service.app:app", "--host", "0.0.0.0", "--port", "8000"]
