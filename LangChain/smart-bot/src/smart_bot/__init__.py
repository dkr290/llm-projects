import argparse

import requests
import urllib3
from langsmith import Client, tracing_context

from .smart_bot import QAResponse, SmartBot


def _create_langsmith_client() -> Client:
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    session = requests.Session()
    session.verify = False
    return Client(session=session)


def _print_response(question: str, response: QAResponse) -> None:
    print(f"\nQuestion: {question}")
    print("-" * 60)
    print(f"Answer: {response.answer}")
    print(f"Confidence: {response.confidence}")
    print(f"Reasoning: {response.reasoning}")
    print(f"Follow-up questions: {response.follow_up_questions}")
    print(f"Sources needed: {response.sources_needed}")
    print("-" * 60)


def ask_single_questions() -> None:
    ls_client = _create_langsmith_client()
    bot = SmartBot()
    questions = [
        "What is the capital of France?",
        "What is the largest planet in our solar system?",
        "What is the boiling point of water?",
        "Who painted the Mona Lisa?",
    ]

    print("=" * 60)
    print("SMART Q&A BOT DEMO (single questions)")
    print("=" * 60)
    with tracing_context(client=ls_client):
        for question in questions[:2]:
            response = bot.ask(question)
            _print_response(question, response)
    ls_client.flush()


def ask_batch_questions() -> None:
    ls_client = _create_langsmith_client()
    bot = SmartBot()
    questions = [
        "What is Python?",
        "What is Javascript?",
        "What is Rust?",
    ]

    print("=" * 60)
    print("SMART Q&A BOT DEMO (batch questions)")
    print("=" * 60)
    with tracing_context(client=ls_client):
        responses: list[QAResponse] = bot.ask_batch(questions)
        for question, response in zip(questions, responses):
            _print_response(question, response)
    ls_client.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description="Smart Q&A Bot CLI")
    parser.add_argument(
        "mode",
        nargs="?",
        choices=["ask-single", "ask-batch"],
        default="ask-single",
        help="Mode to run: 'ask-single' (default) or 'ask-batch'",
    )
    args = parser.parse_args()

    if args.mode == "ask-single":
        ask_single_questions()
    elif args.mode == "ask-batch":
        ask_batch_questions()
