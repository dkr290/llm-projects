"""Research agent built on top of the OpenAI Agents SDK."""

from agents import Agent, Runner, WebSearchTool
from agents.model_settings import ModelSettings
from agents.result import RunResult

from config.config import get_openai_model

DEFAULT_TASK = "Most popular AI Agent frameworks in 2026"

INSTRUCTIONS = """
You are a research assistant. Given a search term, you search the web for that term and
produce a concise summary of the results. The summary must 2-3 paragraphs and less than 300 words.
Capture the main points and be succinct. Reply only with the summary.
"""


def build_search_agent() -> Agent:
    """Create an agent capable of searching the web for a topic."""
    settings = ModelSettings(tool_choice="required")

    return Agent(
        name="Search Agent",
        instructions=INSTRUCTIONS,
        tools=[WebSearchTool()],
        model=get_openai_model(),
        model_settings=settings,
    )


async def run_research(task: str) -> RunResult:
    """Run a web research task and return the agent result."""
    agent = build_search_agent()

    return await Runner.run(agent, task)