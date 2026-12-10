"""Planning agent built on top of the OpenAI Agents SDK.

Turns a research query into a structured plan of web searches
(structured output via the WebSearchPlan pydantic model).
"""

from agents import Agent, Runner
from agents.result import RunResult
from pydantic import BaseModel, Field

from config.config import get_openai_model

DEFAULT_NUM_SEARCHES = 5


class WebSearchItem(BaseModel):
    reason: str = Field(description="Your reasoning for why this search is important to the query.")
    query: str = Field(description="The search term to use for the web search.")


class WebSearchPlan(BaseModel):
    searches: list[WebSearchItem] = Field(description="A list of web searches to perform to best answer the query.")


INSTRUCTIONS = f"""
You are a research assistant. Given a user query, come up with a set of web searches
to perform to best answer the query. Output {DEFAULT_NUM_SEARCHES} terms to query for.
"""


def build_planner_agent() -> Agent:
    """Create an agent that outputs a structured list of search queries."""
    return Agent(
        name="Planner Agent",
        instructions=INSTRUCTIONS,
        model=get_openai_model(),
        output_type=WebSearchPlan,
    )


async def plan_searches(task: str) -> RunResult:
    """Run the planner on a research query.

    ``result.final_output`` is an instance of :class:`WebSearchPlan`.
    """
    agent = build_planner_agent()

    return await Runner.run(agent, task)