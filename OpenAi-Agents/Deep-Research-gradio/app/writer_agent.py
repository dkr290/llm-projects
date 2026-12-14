"""Writer agent built on top of the OpenAI Agents SDK.

Takes a query (and optionally some research notes) and writes a long,
detailed Markdown report as structured output (:class:`ReportData`).
"""

from agents import Agent, Runner
from agents.result import RunResult
from pydantic import BaseModel, Field

from config.config import get_openai_model

INSTRUCTIONS = """
You are a senior researcher tasked with writing a cohesive report for a research query.
You will be provided with the original query, and some research.
Generate a comprehensive report based on the research and the query.
The final output should be in markdown format, and it should be lengthy and detailed. Aim
for 5-10 pages of content, at least 1000 words.
"""


class ReportData(BaseModel):
    short_summary: str = Field(description="A short 2-3 sentence summary of the findings.")
    markdown_report: str = Field(description="The final report")
    follow_up_questions: list[str] = Field(description="Suggested topics to research further")


def build_writer_agent() -> Agent:
    """Create an agent that writes a structured Markdown report (no tools)."""
    return Agent(
        name="Writer Agent",
        instructions=INSTRUCTIONS,
        model=get_openai_model(),
        output_type=ReportData,
    )


async def write_report(query: str, research_notes: str = "") -> RunResult:
    """Run the writer agent on a query.

    ``result.final_output`` is an instance of :class:`ReportData`.
    Optionally pass collected research (e.g. joined search summaries) as notes.
    """
    agent_input = f"Query: {query}"
    if research_notes.strip():
        agent_input += f"\n\nResearch:\n{research_notes}"

    agent = build_writer_agent()

    return await Runner.run(agent, agent_input)