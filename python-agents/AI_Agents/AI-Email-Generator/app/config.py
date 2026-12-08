# configuation file common to read configs

import os

from dotenv import load_dotenv

load_dotenv()


def get_model_provider() -> str:
    return os.getenv("MODEL_PROVIDER", "openai").strip().lower()



def get_opeani_api_key() -> str:
    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise ValueError("OPENAI_API_KEY is missing in .env file.")

    return api_key

def get_openai_model() -> str:
    return os.getenv("OPENAI_MODEL","gpt-4o-mini")


def get_deepseek_api_key() -> str:
    api_key = os.getenv("DEEPSEEK_API_KEY")

    if not api_key:
        raise ValueError("DEEPSEEK_API_KEY is missing in .env file.")

    return api_key


def get_deepseek_model() -> str:
    return os.getenv("DEEPSEEK_MODEL", "deepseek-chat")



def lmstudio_api_key() -> str:
    api_key = os.getenv("LMSTUDIO_API_KEY")
    if not api_key:
        # LM Studio runs locally and doesn't require auth, but the OpenAI SDK
        # raises "Missing credentials" if the key is empty/absent. Use a dummy key.
        return "lm-studio-local"
    return api_key


def lmstudio_model() -> str:
    return os.getenv("LMSTUDIO_MODEL","qwen4-a3b")
