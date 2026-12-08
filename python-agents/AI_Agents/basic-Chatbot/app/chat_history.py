def format_chat_history(history: list):
    if not history:
        return "No Conversation yet"

    markdown_text =""
    for message in history:
        role = message["role"]
        content=message["content"]

        if role == "user":
            markdown_text+=f"**User:** {content}\n"
        elif role =="assistant":
            markdown_text += f"**Assistant:** {content}\n"
    return markdown_text


def chat_with_history(user_message: str,history: list):
    if history is None:
        history = []
    if not user_message or not user_message.strip():
        return "",format_chat_history(history),history
