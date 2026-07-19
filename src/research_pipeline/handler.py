"""AWS Lambda entry point + Discord delivery.

WHY Lambda: the resume line says "run on a scheduled AWS Lambda, deliver to
Discord." EventBridge fires this handler on a cron; it runs the crew and POSTs
the brief to a Discord webhook. No server, no idle cost.

WHY webhook not a bot: a webhook is a single URL with no gateway connection to
maintain — perfect for fire-and-forget scheduled posts and trivial to store as
one secret.
"""

from __future__ import annotations

import json
import os

import requests

from research_pipeline.crew import run_research

# Discord hard-caps a message at 2000 chars. We chunk on that boundary so a long
# brief posts as several messages instead of getting rejected with a 400.
_DISCORD_LIMIT = 1900  # leave headroom for code-fence wrappers
_HTTP_TIMEOUT = 15


def _post_to_discord(webhook_url: str, content: str) -> None:
    """POST content to a Discord webhook, chunked to the 2000-char limit."""
    # Split into <=_DISCORD_LIMIT slices on newline boundaries where possible so
    # we don't cut a sentence mid-word.
    chunks: list[str] = []
    remaining = content
    while remaining:
        if len(remaining) <= _DISCORD_LIMIT:
            chunks.append(remaining)
            break
        # Prefer to break at the last newline within the window.
        split = remaining.rfind("\n", 0, _DISCORD_LIMIT)
        if split <= 0:
            split = _DISCORD_LIMIT
        chunks.append(remaining[:split])
        remaining = remaining[split:].lstrip("\n")

    for chunk in chunks:
        resp = requests.post(
            webhook_url,
            json={"content": chunk},
            timeout=_HTTP_TIMEOUT,
        )
        resp.raise_for_status()


def handler(event: dict, context: object) -> dict:
    """Lambda handler.

    Reads the topic from the event (or TOPIC env var), runs the crew, and
    delivers the brief to Discord. Returns a small status dict for CloudWatch.

    Args:
        event: EventBridge/manual payload. Optional key: ``topic``.
        context: Lambda context (unused).
    """
    topic = (event or {}).get("topic") or os.environ.get(
        "TOPIC", "the latest developments in agentic AI frameworks"
    )
    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL")

    brief = run_research(topic)

    delivered = False
    if webhook_url:
        header = f"**Research Brief: {topic}**\n\n"
        _post_to_discord(webhook_url, header + brief)
        delivered = True

    return {
        "statusCode": 200,
        "body": json.dumps(
            {"topic": topic, "delivered_to_discord": delivered, "chars": len(brief)}
        ),
    }


# Allow `python -m research_pipeline.handler "some topic"` for local runs.
if __name__ == "__main__":
    import sys

    _topic = sys.argv[1] if len(sys.argv) > 1 else None
    print(handler({"topic": _topic} if _topic else {}, None))
