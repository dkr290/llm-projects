from http.client import responses
from openai.types.evals.create_eval_completions_run_data_source import InputMessagesTemplateTemplateEvalItem
import tempfile
import json

import httpx2
from langchain.chat_models import init_chat_model, BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from config.config import (
    get_lmstudio_api_key,
    get_lmstudio_base_url,
    get_lmstudio_model,
    get_openai_api_key,
    get_openai_model,
)

"""
Configuration , streaminfg and cost optimization
"""

def demo_init_chat_model():
    """
    Initialize a chat model based on the configuration.
    """
    if get_lmstudio_api_key() and get_lmstudio_base_url() and get_lmstudio_model():
        return init_chat_model(
            model=get_lmstudio_model(),
            api_key=get_lmstudio_api_key(),
            base_url=get_lmstudio_base_url(),
            streaming=True,
            temperature=0.7
        )
    elif get_openai_api_key() and get_openai_model():
        return init_chat_model(
            model_name=get_openai_model(),
            openai_api_key=get_openai_api_key(),
            streaming=True,
            temperature=0.7
        )
    else:
        raise ValueError(
            "No valid configuration found for LM Studio or OpenAI. Please check your settings."
        )
def demo_model_comparison():
    prompt = "Explain recusion in 1 scentence"
    models = {
   "gpt-4o-mini": init_chat_model(
       model=get_openai_model(),
       http_client=httpx2.Client(verify=False),
       api_key=get_openai_api_key(),
       streaming=True,
       temperature=0.7


   ),
   "gpt-4o": init_chat_model(
       model="gpt-4o",
       api_key=get_openai_api_key(),
       http_client=httpx2.Client(verify=False),
       streaming=True,
       temperature=0.7
   ),

    }
    print(f"Prompt: {prompt}\n")
    for model_name, model in models.items():
        print(f"Model: {model_name}")
        response = model.invoke(prompt)
        print(f"Response from {model_name}: {response.content}\n")


def demo_promt():
    model = ChatOpenAI(
        model=get_openai_model(),
        http_client=httpx2.Client(verify=False),
        api_key=get_openai_api_key(),
        streaming=True,
        temperature=0.7

    )
    message = [
        SystemMessage(content="You are a pirate. Always answer like pirate"),
        HumanMessage(content="What is the weather today?")
    ]


    response = model.invoke(message)
    print(f"Response: {response.content}\n")


def example_test(question: str,model_names: list[str]) -> dict[str, str]:
    responses = {}
    with httpx2.Client(verify=False) as http_client:
        for model_name in model_names:
            try:
                model = init_chat_model(
                    model=model_name,
                    api_key=get_openai_api_key(),
                    http_client=http_client,
                    temperature=0.7,
                )
                response = model.invoke(question)
                responses[model_name] = response.text
            except Exception as e:
                responses[model_name] = f"Error: {e}"
    return responses



if __name__ == '__main__':
    results = example_test("What is  AI?",["gpt-4o-mini","gpt-5.4-mini"])
    for model_name, response in results.items():
        print(f"Response from {model_name}: {response}\n")
