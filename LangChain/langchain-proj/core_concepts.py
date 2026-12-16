import json

import httpx2
from langchain.chat_models import init_chat_model
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from config.config import (
    get_lmstudio_api_key,
    get_lmstudio_base_url,
    get_lmstudio_model,
    get_openai_api_key,
    get_openai_model,
)


def demo_basic_chain():
    """Demonstrates a basic chain using LCEL and Runnables."""

    # Component 1: Define the prompt template using LCEL
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful assistant."),
        ("user", "Answer in one sentence: {question}"),
    ])
    model = ChatOpenAI(
        model=get_lmstudio_model(),
        api_key=get_lmstudio_api_key(),
        base_url=get_lmstudio_base_url(),
        temperature=0.7
    )

    parser = StrOutputParser()
    chain = prompt | model | parser

    result = chain.invoke({"question": "What is LangChain"})
    print(f"Response: {result}")

    return chain

def demo_batch_execution():
    """Demonstrate batch execution for multiply inputs"""
    prompt  = ChatPromptTemplate.from_template("Translate the text to French {text}")


    model  = ChatOpenAI(
        model=get_openai_model(),
        api_key=get_openai_api_key(),
        http_client=httpx2.Client(verify=False),
        temperature=0.7

    )

    parser = StrOutputParser()
    chain = prompt | model | parser


    #Batch - run with multiple inputs at once
    inputs   = [{"text":"Hello how are you"},{"text":"What is your name"},{"text":"I love programming"}]
    results  = chain.batch(inputs)

    for text in zip(inputs, results):
        print(f"Input: {text[0]['text']} => Output: {text[1]}")

def demo_streaming():
    """Demonstrate streaming output from the model"""
    prompt  = ChatPromptTemplate.from_template("Tell me story about {topic}")

    model  = ChatOpenAI(
        model=get_openai_model(),
        api_key=get_openai_api_key(),
        http_client=httpx2.Client(verify=False),
        temperature=0.7,
        streaming=True
    )

    parser = StrOutputParser()
    chain = prompt | model | parser

    #Streaming - run with a single input and stream the output
    print("Streaming output:")
    for char in chain.stream({"topic":"nature"}):
        print(char, end="", flush=True)


def demo_schema_inspection():
    """Demonstrate schema inspection for the model"""
    prompt  = ChatPromptTemplate.from_template("Summarize the following {text}")

    model  = ChatOpenAI(
        model=get_openai_model(),
        api_key=get_openai_api_key(),
        http_client=httpx2.Client(verify=False),
        temperature=0.7,
        streaming=True
    )

    parser = StrOutputParser()
    chain = prompt | model | parser

    #Schema inspection - get the input and output schema of the chain
    print("Input schema:")
    print(json.dumps(chain.input_schema.model_json_schema(), indent=2))
    print("Output schema:")
    print(json.dumps(chain.output_schema.model_json_schema(), indent=2))

def example_demo_chain():
    """
       EXERCISE: Create a chain that:
       1. Takes a product name and target audience
       2. Generates a marketing tagline
       3. Returns just the tagline as a string

       Test with: product="AI Course", audience="developers"
       """
    prompt = ChatPromptTemplate.from_template("Generate a marketing tagline for the product {product} targeting {audience}")

    model = ChatOpenAI(
        model=get_openai_model(),
        api_key=get_openai_api_key(),
        http_client=httpx2.Client(verify=False),
        temperature=0.7,
        max_tokens=1500,
        timeout=60,
        max_retries=3
    )
    output = StrOutputParser()
    chain = prompt | model | output

    given_inputs = {"product": "AI Course", "audience": "developers"}
    result = chain.invoke(given_inputs)
    print(f"Tagline: {result}")

def new_way():

   model = init_chat_model(
        model=get_openai_model(),
        api_key=get_openai_api_key(),
        http_client=httpx2.Client(verify=False),
        temperature=0.7,


   )

if __name__ == "__main__":
    #demo_basic_chain()
    #demo_batch_execution()
    #demo_streaming()
    #demo_schema_inspection()
    example_demo_chain()
