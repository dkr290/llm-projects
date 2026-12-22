
from langsmith.types.custom_charts_section import ChartSingleCustomChartResponseSerializedCommonFilters
from config.config import get_openai_model, get_openai_api_key
from langchain_openai import ChatOpenAI
from langchain.chat_models import init_chat_model
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableParallel, RunnablePassthrough, RunnableLambda, RunnableBranch
import httpx2

model = ChatOpenAI(
    model=get_openai_model(),
    api_key=get_openai_api_key(),
    http_client=httpx2.Client(verify=False),
    temperature=0
)


def demo_basic_chain():
    prompt = ChatPromptTemplate.from_template("Summarize the following text in one scentense: {text}")
    parser = StrOutputParser()

    chain = prompt | model | parser

    result = chain.invoke({"text": "Langchain is a framework for developing applications powered by the language models"})
    print(f"Summary {result}")



def demo_parallel_chain():

    """Run multiple chains in parallel."""
    # define individual chains
    summarize_prompt = ChatPromptTemplate.from_template(
        "Summarize in two sentences: {text}"
    )
    keywords_prompt = ChatPromptTemplate.from_template(
        "Extract 5 keywords in the following text: {text}\nReturn as a comma-separated list."
    )
    sentiment_prompt = ChatPromptTemplate.from_template(
        "What is the sentiment of the following text? {text}"
    )

    parser = StrOutputParser()

    analysis_chain = RunnableParallel({
    "summary": summarize_prompt | model | parser,
    "keywords": keywords_prompt | model | parser,
    "sentiment": sentiment_prompt | model | parser,
    })

    text= """
    The new AI features are absolutely incredible! Users are loving the
    faster response times and improved accuracy. However, some have noted
    that the pricing could be more competitive. Overall, the product
    launch has been a massive success with record-breaking adoption rates.
    """

# invoke parallel chain
    results = analysis_chain.invoke({"text": text})
    print("Analysys Results:")
    print("Parallel Analysis Results:")
    print(f"    Summary:   {results['summary']}")
    print(f"    Keywords:  {results['keywords']}")
    print(f"    Sentiment: {results['sentiment']}")

def fake_retreiver(input_dict):
    return "LangChain was created by Harrison Chase in 2019. It is a framework for developing applications powered by language models."



def demo_chain_branching():
    """A chain that demonstrates branching functionality."""

    # Different prompts for different intents
    code_prompt = ChatPromptTemplate.from_template(
        "You are a coding expert. Help with: {input}"
    )
    general_prompt = ChatPromptTemplate.from_template(
        "You are a helpful assistant. Answer: {input}"
    )

    # Classifier
    classifier_prompt = ChatPromptTemplate.from_template(
        "Classify this as 'code' or 'general': {input}\nReturn only the classification."
    )

    classifier = classifier_prompt | model | StrOutputParser()

    def is_code_question(input_dict):
        classification = classifier.invoke({"input": input_dict})
        return classification.strip().lower() == "code"

    branch = RunnableBranch(
         (is_code_question, code_prompt |model | StrOutputParser()),
         general_prompt | model | StrOutputParser()
     )
     # Test
    questions = [
        "How do I write a for loop in Python?",
        "What's the weather like today?",
    ]
    for q in questions:
        result = branch.invoke({"input": q})
        print(f"Q: {q}")
        print(f"A: {result[:100]}...\n")

def demo_debbuging():
    prompt = ChatPromptTemplate.from_template("Say hello to {name}")
    chain = prompt | model | StrOutputParser()

    print("Chain input schema", chain.input_schema.model_json_schema())
    print("Chain output schema", chain.output_schema.model_json_schema())

    result = chain.with_config(
        run_name="greeting_chain",
    ).invoke({"name": "Alice"})
    print(f"Result: {result}")


    def log_step(x, step_name=""):
        print(f"[{step_name}] {type(x).__name__}: {str(x)[:100]}")
        return x

    debug_chain = (
        prompt
        | RunnableLambda(lambda x: log_step(x, "after_prompt"))
        | model
        | RunnableLambda(lambda x: log_step(x, "after_model"))
        | StrOutputParser()
    )

    print("\nDebug chain execution:")
    result = debug_chain.invoke({"name": "Debug"})
    print(f"Greeting: {result}")


if __name__ == "__main__":
    #demo_basic_chain()
    #demo_parallel_chain()
    #demo_chain_branching()
    demo_debbuging()
