"""Entry point for the Deep-Research project.

Runs all agents end-to-end (the tutorial's "Orchestrate by Code"):

    planner -> parallel web searches -> writer -> HTML file writer

Usage:
    python main.py ["topic to research"]

Individual agents can still be used from code, e.g.:

    result = await plan_searches(query)      # app.planner_agent
    result = await run_research(query)       # app.research_agent
    result = await write_report(query)       # app.writer_agent
"""

import argparse
import asyncio

from agents import trace

from app.html_agent import render_report_as_html
from app.planner_agent import WebSearchItem, plan_searches
from app.research_agent import DEFAULT_TASK, run_research
from app.writer_agent import ReportData, write_report
from config.config import get_openai_api_key, get_openai_model


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Deep-Research: plan, search and report on a topic with OpenAI Agents."
    )
    parser.add_argument(
        "task",
        nargs="?",
        default=DEFAULT_TASK,
        help=f"Topic to research (default: {DEFAULT_TASK!r})",
    )

    return parser.parse_args()


async def search(item: WebSearchItem) -> str:
    """Run a single planned search with the research agent."""
    input_message = f"Search term: {item.query}\nReason for searching: {item.reason}"
    result = await run_research(input_message)

    return result.final_output


async def run_searches(query: str) -> list[str]:
    """Plan searches with the planner agent, then run them all in parallel."""
    print("Planning searches...")
    result = await plan_searches(f"Query: {query}")
    searches = result.final_output.searches
    print(f"Will perform {len(searches)} searches")

    tasks = [search(item) for item in searches]
    results = await asyncio.gather(*tasks)

    print("Finished searching")

    return list(results)


async def generate_report(query: str, search_results: list[str]) -> ReportData:
    """Hand the collected research to the writer agent.

    The prompt format ("Query: ... / Research: ...") is built inside write_report().
    """
    print("Thinking about report...")
    result = await write_report(query, research_notes="\n\n".join(search_results))

    print("Finished writing report")

    return result.final_output


async def save_html_report(report: ReportData) -> None:
    """Convert the Markdown report into a local HTML file with the HTML agent."""
    print("Writing HTML file...")
    result = await render_report_as_html(report.markdown_report)

    print(result.final_output)  # tool confirmation includes the full path


async def main() -> None:
    args = parse_args()

    # Fail fast with a clear message if the key is not configured.
    get_openai_api_key()

    print(f"Model : {get_openai_model()}")
    print(f"Task  : {args.task}")
    print("-" * 60)

    with trace("Research trace"):
        search_results = await run_searches(args.task)
        report = await generate_report(args.task, search_results)
        await save_html_report(report)

        print("-" * 60)
        print("Short summary:")
        print(report.short_summary)


if __name__ == "__main__":
    asyncio.run(main())