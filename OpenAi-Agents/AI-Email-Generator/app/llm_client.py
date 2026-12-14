from app.config import (
    get_deepseek_api_key,
    get_deepseek_model,
    get_model_provider,
    get_opeani_api_key,
    get_openai_model,
    lmstudio_api_key,
    lmstudio_model,
)
from openai import OpenAI


def get_client_and_model() -> tuple[OpenAI, str, str]:
    provider = get_model_provider()
    if provider == "openai":
        client = OpenAI(api_key=get_opeani_api_key())
        model = get_openai_model()
        return client, model, provider
    if provider == "deepseek":
        client = OpenAI(api_key=get_deepseek_api_key(), base_url="https://api.deepseek.com")
        model = get_deepseek_model()
        return client, model, provider
    if provider == "lmstudio":
        client = OpenAI(api_key=lmstudio_api_key(), base_url="http://192.168.1.155:1234/v1")
        model = lmstudio_model()
        return client, model, provider

    raise ValueError(
        f"Unsupported MODEL_PROVIDER '{provider}'. Expected one of: openai, deepseek, lmstudio."
    )


def call_llm(prompt: str) -> str:
    client, model, provider = get_client_and_model()
    print(f"Using: {provider}")
    print(f"Model: {model}")
    response = client.responses.create(
        model=model,
        input=[
            {
                "role": "system",
                "content": [
                    {
                        "type": "input_text",
                        "text": "You are a helpful AI research assistant",
                    },
                ],
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": prompt,
                    },
                ],
            },
        ],
    )
    print("\n=== Token Usage ===")
    if response.usage:
        print(f"Input tokens: {response.usage.input_tokens}")
        print(f"Output tokens: {response.usage.output_tokens}")
        print(f"Total tokens: {response.usage.total_tokens}")

    return response.output_text
