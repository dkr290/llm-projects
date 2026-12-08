from app.llm_client import call_llm
from app.prompts import build_research_prompt


def generate_research_summary(topic: str) -> str:
    prompt = build_research_prompt(topic)
    result = call_llm(prompt)
    return result
