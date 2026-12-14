"""HTML writer agent built on top of the OpenAI Agents SDK.

Replaces the tutorial's email agent: instead of sending an email, it converts
the Markdown report into a clean HTML file and saves it locally via a custom
function tool (:func:`write_html_file`).
"""
from app.helper import get_completion_model
from pathlib import Path

from agents import Agent, Runner, function_tool,OpenAIChatCompletionsModel
from agents.result import RunResult
from fa_config.config import get_lmstudio_model, get_lmstudio_base_url
from openai import AsyncOpenAI

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"


@function_tool
def write_html_file(file_name: str, html_content: str) -> str:
    """Save an HTML document to the local output directory.

    Args:
        file_name: The file name to save as (e.g. "report.html"). Only a plain
            file name is allowed; it is saved inside the project's output folder.
        html_content: The full HTML content of the document.

    Returns:
        A confirmation message including the absolute path of the written file.
    """
    safe_name = Path(file_name).name  # strip any directory components
    if not safe_name.lower().endswith(".html"):
        safe_name += ".html"

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    target_path = OUTPUT_DIR / safe_name
    target_path.write_text(html_content, encoding="utf-8")

    return f"HTML report saved to {target_path}"



INSTRUCTIONS = """
You are provided with a detailed research report in Markdown format. Use your tool to save it locally,
converting the report into a clean, well presented HTML email page with an appropriate <title>.
Use inline CSS for styling so it renders correctly in email clients, and preserve all headings,
paragraphs and lists from the report. Save the result as "report.html" unless told otherwise.
"""


def build_html_agent() -> Agent:
    """Create an agent that turns a Markdown report into a local HTML file."""
    model = get_completion_model()
    return Agent(
        name="HTML Agent",
        instructions=INSTRUCTIONS,
        tools=[write_html_file],
        model=model,

    )


async def render_report_as_html(markdown_report: str) -> RunResult:
    """Run the HTML agent on a Markdown report.

    ``result.final_output`` is the tool's confirmation string with the file path.
    """
    agent = build_html_agent()

    return await Runner.run(agent, markdown_report)
