"""Custom CrewAI tools the agents call during a research run.

WHY custom tools instead of the built-in SerperDevTool etc.: the resume line
claims "agents call custom tools," and more practically we want zero extra SaaS
keys — the web search hits a self-hostable/DuckDuckGo-style endpoint and the
fetch tool is plain stdlib+requests. Everything degrades gracefully so a crew
run never hard-fails just because one search returned nothing.
"""

from __future__ import annotations

import json
from typing import Type

import requests
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

# Conservative timeout: Lambda has a hard wall-clock budget, and a hung HTTP
# call would burn the whole invocation. Better to return "no result" fast.
_HTTP_TIMEOUT = 15


class WebSearchInput(BaseModel):
    """Input schema for WebSearchTool (CrewAI validates args against this)."""

    query: str = Field(..., description="The search query to look up.")
    max_results: int = Field(5, description="Max results to return (1-10).")


class WebSearchTool(BaseTool):
    """Search the web via DuckDuckGo's HTML endpoint (no API key required).

    WHY DuckDuckGo lite: keyless and rate-tolerant enough for a scheduled
    single-topic run. If you later want higher quality, swap the body for
    Serper/Tavily — the tool contract (query -> list of {title,url,snippet})
    stays identical so the agents don't change.
    """

    name: str = "web_search"
    description: str = (
        "Search the web for a query. Returns a JSON list of results with "
        "title, url, and snippet. Use this to find sources on a topic."
    )
    args_schema: Type[BaseModel] = WebSearchInput

    def _run(self, query: str, max_results: int = 5) -> str:
        try:
            # DuckDuckGo Instant Answer API — keyless JSON. Not a full SERP but
            # enough to seed the researcher with real, citable hits.
            resp = requests.get(
                "https://api.duckduckgo.com/",
                params={"q": query, "format": "json", "no_html": 1},
                timeout=_HTTP_TIMEOUT,
                headers={"User-Agent": "crewai-research-pipeline/1.0"},
            )
            resp.raise_for_status()
            data = resp.json()
        except (requests.RequestException, json.JSONDecodeError) as exc:
            # Return the error as data, not an exception: a single failed search
            # should not abort the whole crew — the agent can try another query.
            return json.dumps({"error": str(exc), "results": []})

        results = []
        # RelatedTopics is DDG's grab-bag of related hits; flatten to our shape.
        for topic in data.get("RelatedTopics", [])[:max_results]:
            if "Text" in topic and "FirstURL" in topic:
                results.append(
                    {
                        "title": topic["Text"][:80],
                        "url": topic["FirstURL"],
                        "snippet": topic["Text"],
                    }
                )
        # Fall back to the abstract if RelatedTopics was empty.
        if not results and data.get("AbstractText"):
            results.append(
                {
                    "title": data.get("Heading", query),
                    "url": data.get("AbstractURL", ""),
                    "snippet": data["AbstractText"],
                }
            )
        return json.dumps({"query": query, "results": results})


class FetchPageInput(BaseModel):
    """Input schema for FetchPageTool."""

    url: str = Field(..., description="The URL to fetch and extract text from.")


class FetchPageTool(BaseTool):
    """Fetch a URL and return trimmed text so an agent can read a source.

    WHY trim to 4000 chars: raw HTML would blow the context budget and cost.
    The analyst only needs the gist to cross-check a claim, not the full DOM.
    """

    name: str = "fetch_page"
    description: str = (
        "Fetch the text content of a web page by URL. Returns up to 4000 "
        "characters of readable text. Use to verify or expand on a source."
    )
    args_schema: Type[BaseModel] = FetchPageInput

    def _run(self, url: str) -> str:
        try:
            resp = requests.get(
                url,
                timeout=_HTTP_TIMEOUT,
                headers={"User-Agent": "crewai-research-pipeline/1.0"},
            )
            resp.raise_for_status()
        except requests.RequestException as exc:
            return json.dumps({"error": str(exc), "url": url})

        # Crude tag strip. Good enough to give the LLM readable text without
        # pulling in a heavy HTML parser (keeps the Lambda deploy package small).
        import re

        text = re.sub(r"<script.*?</script>", " ", resp.text, flags=re.DOTALL | re.I)
        text = re.sub(r"<style.*?</style>", " ", text, flags=re.DOTALL | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return json.dumps({"url": url, "content": text[:4000]})
