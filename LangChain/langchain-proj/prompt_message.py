from langchain_core.load.load import AllowedObject
from langchain_core.messages import HumanMessage,SystemMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from config.config import get_lmstudio_model,get_lmstudio_api_key,get_lmstudio_base_url


prompt  = ChatPromptTemplate.from_template("Tell me {adjective} joke about the {topic}")


messagess = prompt.format_messages(adjective= "funny" , topic = "space travel")
print(messagess)

prompt1 = ChatPromptTemplate.from_messages(
    [
    ("system",
        "You are a helpful assistant that translates {input_language} to {output_language}"),
    ("human",   "{text}"),
    ]
)
msg1 = prompt1.format_messages(
    input_language= "English",
    output_language="French",
    text="I love programming?"
)
model = ChatOpenAI(
    model=get_lmstudio_model(),
    api_key=get_lmstudio_api_key(),
    base_url=get_lmstudio_base_url(),
    temperature=0.7
)

response  = model.invoke(msg1)

print(response.content)
