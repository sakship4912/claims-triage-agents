#!/usr/bin/env bash
# Builds both services and runs them on a local Kubernetes cluster (kind).
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v kind >/dev/null; then
  curl -fsSLo /tmp/kind https://github.com/kubernetes-sigs/kind/releases/download/v0.33.0/kind-linux-amd64
  sudo install /tmp/kind /usr/local/bin/kind
fi
if ! command -v kubectl >/dev/null; then
  version=$(curl -fsSL https://dl.k8s.io/release/stable.txt)
  curl -fsSLo /tmp/kubectl "https://dl.k8s.io/release/$version/bin/linux/amd64/kubectl"
  sudo install /tmp/kubectl /usr/local/bin/kubectl
fi

docker build --target policy-agent -t policy-agent:local .
docker build --target claims-service -t claims-service:local .

kind get clusters | grep -qx claims || kind create cluster --name claims --wait 120s
kubectl config use-context kind-claims
kind load docker-image policy-agent:local claims-service:local --name claims

kubectl apply -f k8s/
kubectl rollout restart deployment/policy-agent deployment/claims-service
kubectl rollout status deployment/policy-agent --timeout=120s
kubectl rollout status deployment/claims-service --timeout=120s
kubectl get pods

echo "Both services are running. Next:"
echo "  kubectl port-forward service/claims-service 8000:8000"
echo "  python smoke.py        (in a second terminal)"
