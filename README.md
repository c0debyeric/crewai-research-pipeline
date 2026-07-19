<div align="center">

# 🤖 CrewAI Multi-Agent Research & Delivery Pipeline

**A hierarchical AI crew that researches any topic, fact-checks its own sources, and ships a polished brief to Discord — on a schedule, serverless, and 100% Infrastructure-as-Code.**

[![CrewAI](https://img.shields.io/badge/CrewAI-hierarchical-FF5A50?style=flat-square)](https://docs.crewai.com/)
[![AWS Lambda](https://img.shields.io/badge/AWS-Lambda-FF9900?style=flat-square&logo=awslambda&logoColor=white)](https://aws.amazon.com/lambda/)
[![Amazon Bedrock](https://img.shields.io/badge/Amazon-Bedrock-232F3E?style=flat-square&logo=amazon&logoColor=white)](https://aws.amazon.com/bedrock/)
[![Terraform](https://img.shields.io/badge/Terraform-managed-7B42BC?style=flat-square&logo=terraform&logoColor=white)](https://www.terraform.io/)
[![GitHub OIDC](https://img.shields.io/badge/CI-GitHub%20OIDC-2088FF?style=flat-square&logo=githubactions&logoColor=white)](https://docs.github.com/en/actions/deployment/security-hardening-your-deployments/about-security-hardening-with-openid-connect)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)

</div>

---

## ✨ What it does

Give it a topic. A **manager agent** breaks the work apart and delegates to three specialists — one gathers real sources, one cross-checks them for contradictions and weak evidence, and one writes the final brief. The result lands in your Discord. When it's not running, **nothing is running** — zero idle cost.

```
        ⏰ EventBridge (cron)
                │  invokes
                ▼
        🪣 AWS Lambda (container image)
                │  runs
                ▼
        🧠 CrewAI Crew  ── Process.hierarchical ──►  👔 Manager (Sonnet 4)
                                                          │ plans · delegates · validates
        ┌──────────────────────┬──────────────────────────┴────────────────────┐
        ▼                      ▼                                                 ▼
   🔎 Researcher          🔬 Analyst                                        ✍️ Editor
   (Haiku · tools)        (Sonnet)                                          (Sonnet)
   web_search +           cross-checks &                                    writes final
   fetch_page            ranks by evidence                                  markdown brief
        │
        └──►  🟧 Bedrock Claude (via litellm)     ──►  📬 Discord webhook
```

## 🌟 Features

- **🏛️ True hierarchical orchestration** — uses CrewAI's `Process.hierarchical`, where an auto-spawned manager agent delegates tasks and validates output. Not a hardcoded A→B→C pipeline.
- **🎚️ Model-tier routing** — agents request a *tier* (`smart`/`fast`), not a model. Route reasoning work to Sonnet and high-volume tool calls to Haiku; swap the whole fleet's cost/quality profile from one file.
- **🛠️ Custom tools** — keyless `web_search` + `fetch_page` built on CrewAI's `BaseTool`, with Pydantic-validated inputs and graceful degradation (a failed call returns data, never crashes the crew).
- **☁️ Serverless & scheduled** — runs on a container-image Lambda triggered by EventBridge cron. Scales to zero between runs.
- **🔐 Zero stored secrets** — CI deploys via GitHub OIDC, assuming a short-lived role scoped to this repo. No long-lived AWS keys anywhere.
- **📦 100% Terraform-managed** — Lambda, least-privilege IAM, ECR, EventBridge, and the OIDC trust are all codified.
- **📨 Discord delivery** — auto-chunks briefs to Discord's 2,000-char limit on clean boundaries.

## 🧰 Tech Stack

| Layer | Technology |
|-------|-----------|
| **Agent framework** | [CrewAI](https://docs.crewai.com/) 1.15 (`Process.hierarchical`, `BaseTool`) |
| **LLM inference** | Amazon Bedrock — Claude Sonnet 4 (reasoning) + Claude Haiku 4.5 (bulk), via litellm |
| **Compute** | AWS Lambda (container image, Python 3.11 base) |
| **Scheduling** | Amazon EventBridge (cron) |
| **IaC** | Terraform (`>= 1.9`, AWS provider `>= 5.60`) |
| **CI/CD** | GitHub Actions + OIDC (build → push ECR → update Lambda) |
| **Packaging** | `uv` (lockfile-pinned, reproducible builds) |
| **Delivery** | Discord webhook |

## 🚀 Quickstart (local)

```bash
uv sync
export AWS_REGION=us-east-1          # Bedrock creds via the standard AWS chain
PYTHONPATH=src uv run python -m research_pipeline.handler "how do vector databases work"
```

Watch the terminal: the manager reasons, delegates, and the agents call tools live. Set `DISCORD_WEBHOOK_URL` to also post the brief to Discord.

## ☁️ Deploy

Infra is Terraform; code ships via GitHub Actions + OIDC.

```bash
cd terraform
terraform init
terraform apply \
  -var="ecr_image_uri=<account>.dkr.ecr.us-east-1.amazonaws.com/crewai-research-pipeline:latest" \
  -var="discord_webhook_url=$DISCORD_WEBHOOK_URL"
```

Then set the repo variable `AWS_DEPLOY_ROLE_ARN` (from the `github_deploy_role_arn` output) and push to `main` — CI builds the container, pushes to ECR, and updates the Lambda.

> [!NOTE]
> **Model choice:** Opus 4.7/4.8 currently reject litellm tool calls on Bedrock Converse ([litellm#31582](https://github.com/BerriAI/litellm/issues/31582)). Hierarchical mode leans hard on tool/delegation calls, so this project uses Sonnet 4 / Haiku 4.5, which round-trip tools cleanly.

> [!NOTE]
> If the GitHub OIDC provider already exists in your AWS account, swap the `aws_iam_openid_connect_provider.github` resource for a `data` source (or `terraform import` it) to avoid an `EntityAlreadyExists` error on first apply.

## 🗂️ Project layout

```
src/research_pipeline/
  llm_config.py      # Bedrock model-tier routing (smart / fast)
  crew.py            # hierarchical crew: Researcher / Analyst / Editor + manager
  handler.py         # Lambda entry point + Discord delivery
  tools/web_tools.py # custom CrewAI tools: web_search, fetch_page
terraform/           # container Lambda, least-priv IAM, EventBridge, GitHub OIDC
.github/workflows/   # OIDC build-push-deploy
Dockerfile           # AWS Lambda Python 3.11 base + uv deps
```

## 🧭 Design decisions worth knowing

1. **Hierarchical over sequential** — a manager that *delegates and validates* beats a fixed order for open-ended research.
2. **Tiered models over one model** — cost discipline: cheap tier for volume, smart tier for judgment.
3. **Container over zip** — CrewAI + litellm + boto3 exceed Lambda's 250 MB layer limit; container images allow up to 10 GB.
4. **OIDC over access keys** — CI holds no long-lived AWS credentials; it assumes a repo-scoped role via a short-lived token.

## 📈 Roadmap

- [ ] Swap DuckDuckGo for a higher-quality search backend (Tavily / Serper)
- [ ] Add an eval harness to score brief quality against a golden set
- [ ] Optional [MCP](https://modelcontextprotocol.io/) tool access via CrewAI's `MCPServerAdapter` / AgentCore Gateway
- [ ] Persist briefs to S3 with a searchable index

---

<div align="center">
<sub>Built with CrewAI · Amazon Bedrock · Terraform — orchestration you can read in five files.</sub>
</div>
