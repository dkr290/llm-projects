from openai import OpenAI

from .config import (
    get_deepseek_api_key,
    get_deepseek_model,
    get_model_provider,
    get_opeani_api_key,
    get_openai_model,
    lmstudio_api_key,
    lmstudio_model,
)


def of_get_client_and_model() -> tuple[OpenAI, str, str]:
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
