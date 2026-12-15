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
prompt = ChatPromptTemplate(
     "You are helpfull assistant. Answer in once scentence: {question}"
 )
model = ChatOpenAI(
    model=get_lmstudio_model(),
    api_key=get_lmstudio_api_key(),
    base_url=get_lmstudio_base_url(),
    temperature=0.7
)

parser = StrOutputParser()
chain = prompt | model | parser
