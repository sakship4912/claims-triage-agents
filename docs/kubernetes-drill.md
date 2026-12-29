# Kubernetes drill: break it, then fix it

Run on a local kind cluster (Kubernetes 1.37), 29 Dec 2026.

| What was broken | What happened | Why | Fix |
|---|---|---|---|
| `kubectl scale deployment/policy-agent --replicas=0` | Claims still worked, but each went to a reviewer | The Service had no pod to send requests to, and the graph treats a failed call as "ask a person" | Scale back to 2. The first claim sent straight after still failed; the next one worked |
| `kubectl set image deployment/policy-agent policy-agent=policy-agent:missing` | The new pod showed `ErrImagePull`; claims carried on as normal | A rolling update keeps the old pods until new ones are ready | `kubectl rollout undo deployment/policy-agent` |
| `kubectl delete pod -l app=claims-service` while a claim waited for review | A new pod started, but the claim was gone (404) | The graph state is in the pod's memory | Store the state in a database, which would also allow a second copy |
| Changed `ANSWER_SOURCE` in the ConfigMap | Running pods kept the old value | Environment variables are read only when a container starts | `kubectl rollout restart deployment/policy-agent` |
