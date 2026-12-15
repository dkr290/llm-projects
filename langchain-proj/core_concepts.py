from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from config.config import (
 get_lmstudio_api_key,
 get_lmstudio_base_url,
 get_lmstudio_model,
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
    prompt  = ChatPromptTemplate.from_template("Translatethetext to French {text}")


    model  = ChatOpenAI(
        model=get_lmstudio_model(),
        api_key=get_lmstudio_api_key(),
        base_url=get_lmstudio_base_url(),
        temperature=0.7

    )
    parser = StrOutputParser()
    chain = prompt | model | parser


    #Batch - run with multiple inputs at once
    inputs   = [{"text":"Hello how are you"},{"text":"Good Morning"}]










if __name__ == "__main__":
    demo_basic_chain()
