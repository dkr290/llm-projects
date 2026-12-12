from agents import OpenAIChatCompletionsModel
from fa_config.config import get_lmstudio_base_url, get_lmstudio_model
from openai import AsyncOpenAI


def get_completion_model() -> OpenAIChatCompletionsModel:
    client = AsyncOpenAI(
        base_url=get_lmstudio_base_url(),
        api_key="lm-studio-local",
    )
    model = OpenAIChatCompletionsModel(
        model=get_lmstudio_model(),
        openai_client=client,
    )
    return  model
