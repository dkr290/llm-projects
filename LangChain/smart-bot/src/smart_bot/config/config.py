import os

from dotenv import load_dotenv

load_dotenv()


def get_openai_api_key() -> str:
    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise ValueError("OPENAI_API_KEY is missing in .env file.")

    return api_key


def get_openai_model() -> str:
    return os.getenv("OPENAI_MODEL", "gpt-4o-mini")


def get_sales_manager_model() -> str:
    return os.getenv("OPENAI_MANAGER_MODEL", get_openai_model())


def get_deepseek_api_key() -> str:
    api_key = os.getenv("DEEPSEEK_API_KEY")

    if not api_key:
        raise ValueError("DEEPSEEK_API_KEY is missing in .env file.")

    return api_key


def get_deepseek_base_url() -> str:
    return os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")


def get_deepseek_model() -> str:
    return os.getenv("DEEPSEEK_MODEL", "deepseek-chat")


def get_lmstudio_api_key() -> str:
    api_key = os.getenv("LMSTUDIO_API_KEY")
    if not api_key:
        # LM Studio runs locally and doesn't require auth, but the OpenAI SDK
        # raises "Missing credentials" if the key is empty/absent. Use a dummy key.
        return "lm-studio-local"
    return api_key


def get_lmstudio_base_url() -> str:
    return os.getenv("LMSTUDIO_BASE_URL", "http://192.168.1.155:1234/v1")


def get_lmstudio_model() -> str:
    return os.getenv("LMSTUDIO_MODEL", "qwen4-35b-a3b")


def get_use_email() -> bool:
    return os.getenv("USE_EMAIL", "true").strip().lower() in {"1", "true", "yes"}


def load_langsmith():
    """Loads LangSmith environment variables into the current process if they are missing."""
    if  os.getenv("LANGSMITH_API_KEY"):
        project_name = os.getenv("LANGSMITH_PROJECT", "Smart Q&A Bot Project")

            # Set default tracing settings if not present
        if not os.getenv("LANGCHAIN_TRACING_V2"):
            os.environ["LANGCHAIN_TRACING_V2"] = "true"

        if not os.getenv("LANGSMITH_ENDPOINT"):
            os.environ["LANGSMITH_ENDPOINT"] = "https"
        # If not already in env, we can try to load
        print(f"Langsmith is configured - Project {os.getenv(project_name)}")
