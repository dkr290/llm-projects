
from agents import (
    Agent,
    Runner,
    RunResultStreaming,
)
from app.helper import get_completion_model
from dotenv import load_dotenv

load_dotenv(override=True)


def load_agent(name: str,user_prompt: str) -> RunResultStreaming:
    model = get_completion_model()
    agent = Agent(name=name,instructions="You are joker teller", model=model)
    result = Runner.run_streamed(agent,user_prompt)
    return result
