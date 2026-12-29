"""Checks a running copy of both services: python smoke.py http://localhost:8000"""

import sys

import httpx

url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
claim = {"policy_number": "P-1", "amount": 2000, "days_since_incident": 3}
known = "What is the limit on ambulance charges in the Health Protector policy?"
unknown = "Does the policy cover space travel?"

with httpx.Client(base_url=url, timeout=120) as http:
    clear = http.post("/claims", json=claim | {"question": known}).json()
    assert clear["status"] == "ready_for_processing", clear
    unclear = http.post("/claims", json=claim | {"question": unknown}).json()
    assert unclear["status"] == "waiting_for_review", unclear
    review = {"approved": True, "note": "smoke test"}
    done = http.post(f"/claims/{unclear['claim_id']}/review", json=review).json()
    assert done["status"] == "ready_for_processing", done
print("smoke test passed:", clear["policy"]["answer"])
