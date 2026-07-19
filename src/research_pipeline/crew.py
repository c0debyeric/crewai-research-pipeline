"""The research crew: a hierarchical CrewAI team that researches a topic.

This is the concrete thing the resume bullet describes. A *manager* agent
(driven by manager_llm) plans the work and delegates to three specialist agents:

    Researcher -> gathers real sources with the web_search / fetch_page tools
    Analyst    -> cross-checks claims across sources, flags weak/contradictory ones
    Editor     -> synthesizes a clean, structured brief

WHY hierarchical (Process.hierarchical) not sequential: the resume claims "a
manager delegating tasks," and hierarchical is exactly that — CrewAI spawns a
manager that decides which agent runs when and validates their output, instead
of us hardcoding a fixed A->B->C order. It's the CrewAI feature interviewers
probe, so the implementation must actually use it.

WHY only the researcher gets tools: keeping tool access narrow reduces the
manager's delegation search space and prevents the editor from wandering off to
re-search instead of writing. The analyst reasons over what the researcher found.
"""

from __future__ import annotations

from crewai import Agent, Crew, Process, Task

from research_pipeline.llm_config import get_llm
from research_pipeline.tools import FetchPageTool, WebSearchTool


def build_crew(topic: str) -> Crew:
    """Construct the hierarchical research crew for a given topic.

    Args:
        topic: the subject to research and brief on.

    Returns:
        A configured CrewAI Crew ready to `.kickoff()`.
    """
    search_tool = WebSearchTool()
    fetch_tool = FetchPageTool()

    # --- Agents -------------------------------------------------------------
    # allow_delegation=False on workers: the *manager* delegates to them; they
    # should not re-delegate to each other (avoids infinite ping-pong loops that
    # burn tokens in hierarchical mode).
    researcher = Agent(
        role="Research Specialist",
        goal=f"Find credible, current sources about: {topic}",
        backstory=(
            "You are a meticulous researcher. You use the web_search tool to "
            "find sources and fetch_page to read the promising ones. You never "
            "invent facts — every claim you pass on is tied to a URL you saw."
        ),
        tools=[search_tool, fetch_tool],
        llm=get_llm("fast"),  # high-volume tool calls -> cheap tier
        allow_delegation=False,
        verbose=True,
    )

    analyst = Agent(
        role="Critical Analyst",
        goal="Cross-check the researcher's findings and separate solid claims from weak ones",
        backstory=(
            "You are a skeptical analyst. You compare sources against each "
            "other, flag contradictions, note where evidence is thin, and "
            "rank findings by how well-supported they are."
        ),
        llm=get_llm("smart"),  # reasoning-heavy -> Sonnet
        allow_delegation=False,
        verbose=True,
    )

    editor = Agent(
        role="Managing Editor",
        goal="Turn the vetted findings into a clear, structured brief",
        backstory=(
            "You are a sharp editor. You write a concise brief with a summary, "
            "key findings (each with its source), and open questions. No fluff."
        ),
        llm=get_llm("smart"),
        allow_delegation=False,
        verbose=True,
    )

    # --- Tasks --------------------------------------------------------------
    # In hierarchical mode we do NOT pin agent= on the tasks; the manager decides
    # who does what. We describe the work and expected output; the manager routes.
    research_task = Task(
        description=(
            f"Research the topic '{topic}'. Gather at least 3 credible sources, "
            "reading the most relevant ones. Collect concrete facts with their URLs."
        ),
        expected_output="A list of findings, each with a source URL and a short note.",
    )
    analysis_task = Task(
        description=(
            "Review the research findings. Cross-check claims across sources, "
            "flag any contradictions or weakly-supported points, and rank the "
            "findings by strength of evidence."
        ),
        expected_output="An annotated, ranked list of findings with confidence notes.",
    )
    editing_task = Task(
        description=(
            f"Write a final brief on '{topic}' using the vetted findings. "
            "Structure it as: Summary (3-4 sentences), Key Findings (bulleted, "
            "each with its source), and Open Questions."
        ),
        expected_output="A polished markdown brief ready to publish.",
    )

    # --- Crew ---------------------------------------------------------------
    return Crew(
        agents=[researcher, analyst, editor],
        tasks=[research_task, analysis_task, editing_task],
        process=Process.hierarchical,
        # The manager is auto-created from manager_llm; it plans + delegates +
        # validates. Sonnet here because planning/judging quality gates the run.
        manager_llm=get_llm("smart"),
        verbose=True,
    )


def run_research(topic: str) -> str:
    """Run the crew end-to-end and return the final brief as a string."""
    crew = build_crew(topic)
    result = crew.kickoff()
    # CrewOutput -> str: `.raw` holds the last task's text output.
    return result.raw if hasattr(result, "raw") else str(result)
