from config.config import get_lmstudio_model, get_lmstudio_api_key, get_lmstudio_base_url
import langchain_openai

from dotenv import load_dotenv
from langchain_core import __version__ as core_version
from langgraph import version as lg_version
from langchain_openai import ChatOpenAI






print(f"langchain-core version: {core_version}")
print(f"langgraph version: {lg_version.__version__}")
print(f"langchain opeani Version:{langchain_openai.__version__}")

def main():
    llm = ChatOpenAI(
        model=get_lmstudio_model(),
        api_key=get_lmstudio_api_key(),
        base_url=get_lmstudio_base_url(),
        temperature=0
    )
    response = llm.invoke("Say setup complete!, in one word")
    print(f"Response from chat openAI: {response}")


if __name__ == "__main__":
    main()
