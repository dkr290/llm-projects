"""Orchestration layer for the Deep-Research Gradio app.

Coordinates the planner, search, and writer agents and yields live status
updates followed by the final Markdown report so Gradio can stream progress
directly to the user.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import nullcontext

from agents import gen_trace_id, set_tracing_disabled, trace

from app.planner_agent import WebSearchItem, WebSearchPlan, plan_searches
from app.research_agent import run_research
from app.writer_agent import ReportData, write_report
from config.config import get_use_tracing


class ResearchManager:
    """Runs the end-to-end deep research pipeline for a user query."""

    async def run(self, query: str) -> AsyncIterator[str]:
        """Run the deep research process, yielding status updates and the final report."""
        cleaned_query = query.strip()
        if not cleaned_query:
            yield "Please enter a topic to research."
            return

        use_tracing = get_use_tracing()
        set_tracing_disabled(not use_tracing)

        trace_link = ""
        if use_tracing:
            trace_id = gen_trace_id()
            trace_url = f"https://platform.openai.com/traces/trace?trace_id={trace_id}"
            print(f"View trace: {trace_url}")
            trace_context = trace("Research trace", trace_id=trace_id)
            trace_link = f"[View OpenAI trace]({trace_url})"
        else:
            trace_context = nullcontext()

        def with_trace_link(content: str, *, separator: str = "\n\n") -> str:
            if not trace_link:
                return content
            return f"{trace_link}{separator}{content}"

        with trace_context:
            yield with_trace_link("Starting research...")

            search_plan = await self.plan_searches(cleaned_query)
            yield with_trace_link(
                f"Searches planned, starting {len(search_plan.searches)} searches..."
            )

            search_results = await self.perform_searches(search_plan)
            if not search_results:
                yield with_trace_link(
                    "All web searches failed. Check the terminal logs and try again."
                )
                return

            yield with_trace_link(
                f"Completed {len(search_results)}/{len(search_plan.searches)} searches, writing report..."
            )

            report = await self.write_report(cleaned_query, search_results)
            yield with_trace_link(report.markdown_report, separator="\n\n---\n\n")

    async def plan_searches(self, query: str) -> WebSearchPlan:
        """Plan the web searches to perform for the query."""
        result = await plan_searches(f"Query: {query}")
        return result.final_output

    async def perform_searches(self, search_plan: WebSearchPlan) -> list[str]:
        """Perform all planned web searches concurrently, skipping any that fail."""
        tasks = [self.search(item) for item in search_plan.searches]
        results = await asyncio.gather(*tasks)
        return [summary for summary in results if summary is not None]

    async def search(self, item: WebSearchItem) -> str | None:
        """Perform a single web search; log and return None if it fails."""
        input_message = f"Search term: {item.query}\nReason for searching: {item.reason}"
        try:
            result = await run_research(input_message)
            return str(result.final_output)
        except Exception as exc:  # noqa: BLE001
            print(f"Search failed for {item.query!r}: {exc}")
            return None

    async def write_report(self, query: str, search_results: list[str]) -> ReportData:
        """Write the final Markdown report from the collected search summaries."""
        result = await write_report(query, research_notes="\n\n".join(search_results))
        return result.final_output
