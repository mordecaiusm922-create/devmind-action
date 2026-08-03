import json
import os
import sys
import urllib.request
import urllib.error


def env(name, default=""):
    return os.environ.get(name, default)


def fail(msg):
    print(f"::error::{msg}")
    sys.exit(1)


backend_url = env("DEVMIND_BACKEND_URL").rstrip("/")
payload_path = env("DEVMIND_PAYLOAD_PATH")

if not backend_url:
    fail("backend_url input is required.")
if not payload_path or not os.path.isfile(payload_path):
    fail(f"payload_path '{payload_path}' not found.")

with open(payload_path, "r", encoding="utf-8") as f:
    plan_text = f.read()

body = {
    "agent_id": env("DEVMIND_AGENT_ID", "github-actions"),
    "change_type": env("DEVMIND_CHANGE_TYPE", "terraform_plan"),
    "surface": env("DEVMIND_SURFACE", "infrastructure"),
    "payload": plan_text,
    "affects_production": env("DEVMIND_AFFECTS_PRODUCTION", "true").lower() == "true",
}

blast_radius = env("DEVMIND_BLAST_RADIUS")
if blast_radius:
    body["blast_radius"] = blast_radius

req = urllib.request.Request(
    f"{backend_url}/evaluate-change",
    data=json.dumps(body).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST",
)

try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
except urllib.error.HTTPError as e:
    raw = e.read().decode("utf-8", errors="replace")
    fail(f"DevMind backend returned HTTP {e.code}: {raw}")
except urllib.error.URLError as e:
    fail(f"Could not reach DevMind backend at {backend_url}: {e.reason}")

try:
    result = json.loads(raw)
except json.JSONDecodeError:
    fail(f"DevMind backend returned non-JSON response: {raw}")

decision = result.get("decision", "UNKNOWN")
risk_score = result.get("risk_score", "n/a")
why_chain = result.get("why", [])

github_output = os.environ.get("GITHUB_OUTPUT")
if github_output:
    with open(github_output, "a", encoding="utf-8") as f:
        f.write(f"decision={decision}\n")
        f.write(f"risk_score={risk_score}\n")

print("=" * 70)
print(f"DevMind decision: {decision}  (risk score: {risk_score})")
print("=" * 70)
for line in why_chain:
    print(f"  - {line}")
print()

fail_on = [d.strip().upper() for d in env("DEVMIND_FAIL_ON", "BLOCK,ESCALATE").split(",") if d.strip()]
audit_only = env("DEVMIND_AUDIT_ONLY", "false").lower() == "true"

if decision.upper() in fail_on and not audit_only:
    print(f"::error::DevMind blocked this change (decision={decision}).")
    sys.exit(1)
elif decision.upper() in fail_on and audit_only:
    print(f"::warning::DevMind would have blocked this change (decision={decision}), but audit_only=true so the step is not failing.")

sys.exit(0)
