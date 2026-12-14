import asyncio
import json

from agents import Agent, Runner
from config.config import get_openai_api_key, get_openai_model
from pydantic import BaseModel, Field


class EmailReview(BaseModel):
    is_professional: bool = Field(
        description="Whether the email is professional and appropriate"
    )
    number_of_sentences: int = Field(
        description="The number of sentences in the body of the email, not including the greeting and signature"
    )
    contains_placeholders: bool = Field(
        description="Whether the email contains placeholders for personalization"
    )


EMAIL = """
Hi [first_name],

I'm hitting you up to see if you'd like to buy our product. It's really great. You'll miss out if you don't buy it.

Laters.

Ed
"""


async def main() -> None:
    get_openai_api_key()

    print("=== EmailReview JSON Schema ===")
    print(json.dumps(EmailReview.model_json_schema(), indent=2))

    checker = Agent(
        name="Checker",
        instructions="You review potential sales emails",
        model=get_openai_model(),
        output_type=EmailReview,
    )

    result = await Runner.run(checker, EMAIL)
    review: EmailReview = result.final_output

    print("\n=== Structured Review Object ===")
    print(review)
    print(f"is_professional: {review.is_professional}")
    print(f"number_of_sentences: {review.number_of_sentences}")
    print(f"contains_placeholders: {review.contains_placeholders}")


if __name__ == "__main__":
    asyncio.run(main())
