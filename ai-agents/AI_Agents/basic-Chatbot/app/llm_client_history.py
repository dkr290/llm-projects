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
from openai.types.responses import EasyInputMessageParam, ResponseInputParam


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


def call_llm_with_history(prompt: str, history: list[dict[str, str]] | None = None) -> str:
    client, model, provider = get_client_and_model()
    print(f"Using: {provider}")
    print(f"Model: {model}")

    messages: ResponseInputParam = [
        EasyInputMessageParam(
            role="system",
            content="You are a helpful assistant that can answer questions and help with tasks",
        )
    ]

    if history:
        for message in history:
            role = message["role"]
            content = message["content"]
            if role == "user":
                messages.append(EasyInputMessageParam(role="user", content=content))
            elif role == "assistant":
                messages.append(EasyInputMessageParam(role="assistant", content=content))
            elif role == "system":
                messages.append(EasyInputMessageParam(role="system", content=content))
            elif role == "developer":
                messages.append(EasyInputMessageParam(role="developer", content=content))

    messages.append(
        EasyInputMessageParam(
            role="user",
            content=prompt,
        )
    )

    response = client.responses.create(
        model=model,
        input=messages,
    )
    print("\n=== Token Usage ===")
    if response.usage:
        print(f"Input tokens: {response.usage.input_tokens}")
        print(f"Output tokens: {response.usage.output_tokens}")
        print(f"Total tokens: {response.usage.total_tokens}")

    assistant_reply = response.output_text

    if history is not None:
        history.append({"role": "user", "content": prompt})
        history.append({"role": "assistant", "content": assistant_reply})

    return assistant_reply
