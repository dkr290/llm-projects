from app.html_agent import render_report_as_html
from openai.types.responses import ResponseTextDeltaEvent

import asyncio

from app.agent import load_agent

USER_INSTRUCTIONS="Tell me a joke about autonomus ai agents"


async def run():
    result = load_agent("Jokester",USER_INSTRUCTIONS)
    async for event in result.stream_events():
        if (event.type =="raw_response_event" and isinstance(event.data,ResponseTextDeltaEvent)):
            print(event.data.delta,end="",flush=True)
    print()
    await render_report_as_html(result.final_output)


if __name__=="__main__":
    asyncio.run(run())
