# CrewAI Multi-Agent Research & Delivery Pipeline

A hierarchical [CrewAI](https://docs.crewai.com/) crew that autonomously researches a
topic, cross-checks its sources, and delivers a structured brief to Discord —
running on a scheduled AWS Lambda, 100% Terraform-managed, deployed via GitHub OIDC.

## Architecture

```
EventBridge (cron)
      │  invokes
      ▼
AWS Lambda (container image)
      │  runs
      ▼
CrewAI Crew  ── Process.hierarchical ──►  Manager agent (Sonnet 4)
                                              │ plans + delegates + validates
      ┌───────────────────┬───────────────────┴───────────────────┐
      ▼                   ▼                                         ▼
 Researcher           Analyst                                   Editor
 (Haiku, tools)       (Sonnet)                                  (Sonnet)
 web_search +         cross-checks &                            writes final
 fetch_page          ranks findings                             markdown brief
      │
      └──►  Bedrock Claude (litellm)          ──►  brief POSTed to Discord webhook
```

The **manager** agent (`manager_llm`) is created automatically by
`Process.hierarchical`. It decides which specialist runs when, delegates tasks,
and validates their output — the crew is *not* a fixed sequential pipeline.

| Agent | Role | Model tier | Tools |
|-------|------|-----------|-------|
| Manager | Plans, delegates, validates | `smart` (Sonnet 4) | — |
| Researcher | Finds + reads sources | `fast` (Haiku 4.5) | `web_search`, `fetch_page` |
| Analyst | Cross-checks, ranks by evidence | `smart` (Sonnet 4) | — |
| Editor | Writes the final brief | `smart` (Sonnet 4) | — |

Model-tier routing lives in `src/research_pipeline/llm_config.py` — swap the
whole fleet's price/perf profile from one place.

> **Bedrock note:** Opus 4.7/4.8 currently reject litellm tool calls on Bedrock
> Converse (`tools.0.custom.strict`, litellm#31582). This project uses Sonnet 4 /
> Haiku 4.5, which round-trip tools cleanly.

## Run locally

```bash
uv sync
export AWS_REGION=us-east-1              # Bedrock creds via the standard AWS chain
PYTHONPATH=src uv run python -m research_pipeline.handler "your topic here"
```

Set `DISCORD_WEBHOOK_URL` to also post the brief to Discord.

## Deploy

Infra is Terraform; code ships via GitHub Actions + OIDC (no stored AWS keys).

```bash
cd terraform
terraform init
# First apply needs an image; bootstrap by building/pushing once manually,
# or point ecr_image_uri at a placeholder then let CI push the real one.
terraform apply \
  -var="ecr_image_uri=<account>.dkr.ecr.us-east-1.amazonaws.com/crewai-research-pipeline:latest" \
  -var="discord_webhook_url=$DISCORD_WEBHOOK_URL"
```

Then set the repo variable `AWS_DEPLOY_ROLE_ARN` (from the
`github_deploy_role_arn` output) and push to `main` — CI builds the container,
pushes to ECR, and updates the Lambda.

> If the GitHub OIDC provider already exists in your AWS account, replace the
> `aws_iam_openid_connect_provider.github` resource with a `data` source (or
> `terraform import` it) to avoid an `EntityAlreadyExists` error.

## Layout

```
src/research_pipeline/
  llm_config.py      # Bedrock model-tier routing (smart/fast)
  crew.py            # hierarchical crew: Researcher/Analyst/Editor + manager
  handler.py         # Lambda entry point + Discord delivery
  tools/web_tools.py # custom CrewAI tools: web_search, fetch_page
terraform/           # Lambda (container), IAM least-priv, EventBridge, GitHub OIDC
.github/workflows/   # OIDC build-push-deploy
Dockerfile           # AWS Lambda Python 3.11 base + uv deps
```
