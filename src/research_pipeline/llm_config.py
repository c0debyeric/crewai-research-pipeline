"""Model-tier routing for Bedrock Claude models.

WHY tiered routing: each agent role has a different cost/capability sweet spot.
Cheap fast models (Haiku) handle high-volume mechanical work (search summarizing);
mid models (Sonnet) do the reasoning-heavy analysis and final editing. Routing by
tier instead of hardcoding one model per agent lets us swap the whole fleet's
price/perf profile from one place (e.g. drop to Haiku everywhere for a cheap run).

WHY these specific model IDs: Opus 4.7/4.8 on Bedrock currently reject litellm
tool calls (`tools.0.custom.strict` 400 error, see litellm#31582), and hierarchical
CrewAI leans hard on tool/delegation calls — so we deliberately avoid Opus here and
use Sonnet 4 / Haiku 4.5 which round-trip tools cleanly through Bedrock Converse.
"""

from __future__ import annotations

import os

from crewai import LLM

# Bedrock inference-profile IDs. The `bedrock/` prefix tells litellm (CrewAI's
# LLM backend) to route through the Bedrock Converse API rather than direct Anthropic.
# `us.` cross-region inference profiles give higher throughput + failover.
_TIERS: dict[str, str] = {
    # Reasoning + delegation. The manager and analyst need to plan and judge.
    "smart": "bedrock/us.anthropic.claude-sonnet-4-20250514-v1:0",
    # High-volume, latency-sensitive, low-stakes summarizing. Cheapest capable tier.
    "fast": "bedrock/us.anthropic.claude-haiku-4-5-20251001-v1:0",
}

# AWS_REGION must be set (Lambda sets it automatically; locally we default it).
# litellm reads Bedrock creds from the standard AWS chain (env, profile, or the
# Lambda execution role) — no keys are ever hardcoded.
_DEFAULT_REGION = "us-east-1"


def get_llm(tier: str = "smart", *, temperature: float = 0.3) -> LLM:
    """Return a CrewAI LLM bound to the Bedrock model for the given tier.

    Args:
        tier: "smart" (Sonnet, reasoning) or "fast" (Haiku, bulk work).
        temperature: low by default — research/analysis wants determinism, not flair.

    Raises:
        KeyError: if an unknown tier is requested (fail loud, don't silently
            fall back to an expensive model).
    """
    os.environ.setdefault("AWS_REGION", _DEFAULT_REGION)
    model_id = _TIERS[tier]
    return LLM(model=model_id, temperature=temperature)
