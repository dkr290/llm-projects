import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from pydantic import BaseModel, Field
from config.config import get_lmstudio_api_key,get_deepseek_base_url, get_lmstudio_base_url, get_lmstudio_model




llm = ChatOpenAI(
    model=get_lmstudio_model(),
    api_key=get_lmstudio_api_key(),
    base_url=get_lmstudio_base_url()
)
# message = "In one scentense what does it mean for an AI to be autonomus"
# reply = llm.invoke(message)
# print(reply.content)


# messages = [
#     SystemMessage("You are a terse assistant who answers in exactly five words."),
#     HumanMessage("What is the capital of France?"),
# ]
#
#
# for chunk in llm.stream(messages):
#     print(chunk.content, end="", flush=True)
#
# print(10*"-")
#
# messages_as_dicts = [
#     {"role": "system", "content": "You are a terse assistant who answers in exactly five words."},
#     {"role": "user", "content": "What is the capital of France?"},
# ]
# print(llm.invoke(messages_as_dicts).content)
# print("\n")
#
@tool
def get_share_price(symbol: str) -> float:
    """Return the current share price for a given ticker symbol."""
    fake_prices = {"AAPL": 241.5, "GOOG": 168.2, "AMZN": 198.0}
    return fake_prices.get(symbol.upper(), 0.0)
#
# print("name:", get_share_price.name)
# print("description:", get_share_price.description)
# print("args:", get_share_price.args)
# print("called directly:", get_share_price.invoke({"symbol": "AAPL"}))
llm_with_tools = llm.bind_tools([get_share_price])
#
# response = llm_with_tools.invoke("What is the share price of Amazon?")
# print("content:", repr(response.content))
# print("tool_calls:", response.tool_calls)


conversation = [HumanMessage("What is the share price of Amazon?")]
ai_message = llm_with_tools.invoke(conversation)
conversation.append(ai_message)

# Run each requested tool and add its result as a ToolMessage
for call in ai_message.tool_calls:
    if call["name"] == "get_share_price":
        result = get_share_price.invoke(call["args"])
        conversation.append(ToolMessage(content=str(result), tool_call_id=call["id"]))

# Invoke again, now that the model can see the tool result
final = llm_with_tools.invoke(conversation)
print(final.content)
