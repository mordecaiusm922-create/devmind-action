# DevMind Governance Check

A GitHub Action that evaluates a Terraform plan against a [DevMind](https://github.com/mordecaiusm922-create/devmind) governance backend and fails the workflow if the change is risky enough to warrant human review or an outright block — **before** `terraform apply` runs.

DevMind is a deterministic policy engine, not an LLM wrapper. Decisions come back in well under 100ms, with a full `why` chain explaining exactly which signal fired.

## Quickstart

Add this step after generating a plan in your workflow:

```yaml
- name: Terraform plan
  run: |
    terraform plan -out=tfplan
    terraform show -json tfplan > plan.json

- name: DevMind governance check
  uses: mordecaiusm922-create/devmind-action@main
  with:
    backend_url: https://devmind-2cej.onrender.com
    payload_path: plan.json
    affects_production: "true"
```

That's it. If DevMind returns `BLOCK` or `ESCALATE`, this step fails and the workflow stops before `apply` runs.

## Try it against the public demo first

`https://devmind-2cej.onrender.com` is a live, rate-limited (20 req/min per IP) instance running the same engine as this repo. Good for evaluating the Action in a scratch workflow before pointing it at your own backend. For anything beyond evaluation, [run your own instance](https://github.com/mordecaiusm922-create/devmind#quickstart-local) — the demo backend is shared and not meant for production traffic.

## Inputs

| Input | Required | Default | Description |
|---|---|---|---|
| `backend_url` | yes | — | Base URL of your DevMind backend, e.g. `https://your-instance.onrender.com`. No trailing slash. |
| `payload_path` | yes | — | Path to the plan JSON file (output of `terraform show -json`). |
| `agent_id` | no | `github-actions` | Identifier for this pipeline, shown in DevMind's audit trail. |
| `change_type` | no | `terraform_plan` | DevMind `change_type` value. |
| `surface` | no | `infrastructure` | DevMind `surface` value. |
| `affects_production` | no | `true` | Whether this change targets production. |
| `blast_radius` | no | *(unset)* | `process`, `service`, `cluster`, `account`, or `org`. If omitted, DevMind infers it from the plan itself when possible. |
| `fail_on` | no | `BLOCK,ESCALATE` | Comma-separated decisions that should fail the step. |
| `audit_only` | no | `false` | If `true`, never fails the step — just reports the decision. Use this to shadow-test DevMind against real PRs before enforcing it. |

## Outputs

| Output | Description |
|---|---|
| `decision` | `ALLOW`, `REVIEW`, `BLOCK`, or `ESCALATE`. |
| `risk_score` | The numeric risk score (0-100). |

```yaml
- name: DevMind governance check
  id: devmind
  uses: mordecaiusm922-create/devmind-action@main
  with:
    backend_url: https://your-instance.onrender.com
    payload_path: plan.json

- name: Comment on PR if flagged
  if: steps.devmind.outputs.decision == 'ESCALATE'
  run: echo "This plan needs human review: score ${{ steps.devmind.outputs.risk_score }}"
```

## Audit-only mode (recommended for first rollout)

Don't enforce on day one. Run in shadow mode first so you can see what DevMind *would have* blocked without breaking anyone's pipeline:

```yaml
- uses: mordecaiusm922-create/devmind-action@main
  with:
    backend_url: https://your-instance.onrender.com
    payload_path: plan.json
    audit_only: "true"
```

Check the step output in your workflow runs for a week or two, confirm there are no false positives against your real infrastructure, then flip `audit_only` to `false`.

## Full example workflow

```yaml
name: Terraform
on:
  pull_request:
    paths: ["infra/**"]

jobs:
  plan:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: infra
    steps:
      - uses: actions/checkout@v4

      - uses: hashicorp/setup-terraform@v3

      - name: Terraform init
        run: terraform init

      - name: Terraform plan
        run: |
          terraform plan -out=tfplan
          terraform show -json tfplan > plan.json

      - name: DevMind governance check
        uses: mordecaiusm922-create/devmind-action@main
        with:
          backend_url: ${{ secrets.DEVMIND_BACKEND_URL }}
          payload_path: infra/plan.json
          affects_production: ${{ github.base_ref == 'main' }}
```

## How it works

This is a thin composite Action. On each run it:

1. Reads the JSON file at `payload_path`.
2. POSTs it to `{backend_url}/evaluate-change` along with the other inputs.
3. Prints the decision and the full `why` chain to the workflow log.
4. Fails the step (`exit 1`) if the decision is in `fail_on` and `audit_only` is not `true`.

No external dependencies beyond Python's standard library — nothing to install, no supply-chain surface beyond the Action itself.

## What this Action does *not* do

- It does not run `terraform plan` for you — bring your own plan step.
- It does not apply, approve, or modify your infrastructure. It only evaluates and reports.
- It is not a replacement for `terraform plan` review by a human on genuinely ambiguous changes — DevMind's `REVIEW` and `ESCALATE` decisions are designed to route to a human, not to make the final call themselves on the highest-stakes changes.

## Related

- [DevMind core engine](https://github.com/mordecaiusm922-create/devmind) — the governance engine this Action calls. Also runs as a remote MCP server for real-time agent tool-call interception (Claude Desktop, Cursor).

## License

Same license as the core DevMind repository.
