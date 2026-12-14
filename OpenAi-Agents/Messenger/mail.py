import asyncio

from agents import Agent, OpenAIChatCompletionsModel, Runner, function_tool, trace
from config.config import (
    get_deepseek_api_key,
    get_deepseek_base_url,
    get_deepseek_model,
    get_lmstudio_api_key,
    get_lmstudio_base_url,
    get_lmstudio_model,
    get_openai_api_key,
    get_openai_model,
    get_sales_manager_model,
    get_use_email,
)
from messenger.messenger import push, send_email
from openai import AsyncOpenAI

SALES_AGENT_INSTRUCTIONS = """
You are a sales agent working for ComplAI,
a company that provides a SaaS tool for ensuring SOC2 compliance and preparing for audits, powered by AI.
You write compelling sales emails that are likely to get a response.
"""

SALES_MANAGER_INSTRUCTIONS = """
You are a Sales Manager at ComplAI. Your goal is to find the single best cold sales email using the sales_agent tools.
"""

SALES_TOOL_DESCRIPTION = (
    "Use this tool to write a sales email. In the input, just instruct it to write a sales email."
)

TASK = """
Follow these steps:

1. Generate Drafts: Use each of the three sales_agent tools to generate different email drafts.
Just instruct each to write a sales email; no further details are needed.
Do not proceed until all three drafts are ready, one from each tool.

2. Evaluate and Select: Review the drafts and choose the single best email using your judgment of which one is most effective.

3. Use your tool to send the best email (and only the best email) to the user. Only send 1 email.
"""


def send_message(subject: str, text_body: str, html_body: str) -> str:
    if get_use_email():
        send_email(subject, text_body, html_body)
        return "Email sent successfully"

    push(f"Subject: {subject}\n\n{text_body}")
    return "Push notification sent successfully"


@function_tool
def send_email_tool(subject: str, text_body: str, html_body: str) -> str:
    """
    Send out an email with the given subject and body to all sales prospects

    Args:
        subject: The subject of the email
        text_body: The body of the email as plain text
        html_body: The HTML body of the email
    """
    return send_message(subject, text_body, html_body)


async def main() -> None:
    async with (
        AsyncOpenAI(
            base_url=get_deepseek_base_url(),
            api_key=get_deepseek_api_key(),
        ) as deepseek_client,
        AsyncOpenAI(
            base_url=get_lmstudio_base_url(),
            api_key=get_lmstudio_api_key(),
        ) as lmstudio_client,
        AsyncOpenAI(
            api_key=get_openai_api_key(),
        ) as openai_client,
    ):
        deepseek_model = OpenAIChatCompletionsModel(
            model=get_deepseek_model(),
            openai_client=deepseek_client,
        )
        lmstudio_chat_model = OpenAIChatCompletionsModel(
            model=get_lmstudio_model(),
            openai_client=lmstudio_client,
        )
        openai_model = OpenAIChatCompletionsModel(
            model=get_openai_model(),
            openai_client=openai_client,
        )

        sales_agent1 = Agent(
            name="DeepSeek Sales Agent",
            instructions=SALES_AGENT_INSTRUCTIONS,
            model=deepseek_model,
        )
        sales_agent2 = Agent(
            name="LM Studio Sales Agent",
            instructions=SALES_AGENT_INSTRUCTIONS,
            model=lmstudio_chat_model,
        )
        sales_agent3 = Agent(
            name="OpenAI Sales Agent",
            instructions=SALES_AGENT_INSTRUCTIONS,
            model=openai_model,
        )

        tool1 = sales_agent1.as_tool(
            tool_name="sales_agent1",
            tool_description=SALES_TOOL_DESCRIPTION,
        )
        tool2 = sales_agent2.as_tool(
            tool_name="sales_agent2",
            tool_description=SALES_TOOL_DESCRIPTION,
        )
        tool3 = sales_agent3.as_tool(
            tool_name="sales_agent3",
            tool_description=SALES_TOOL_DESCRIPTION,
        )

        tools = [tool1, tool2, tool3, send_email_tool]

        sales_manager = Agent(
            name="Sales Manager",
            instructions=SALES_MANAGER_INSTRUCTIONS,
            tools=tools,
            model=get_sales_manager_model(),
        )

        with trace("Sales Manager across different models"):
            result = await Runner.run(sales_manager, TASK)
        print(result.final_output)


if __name__ == "__main__":
    asyncio.run(main())
