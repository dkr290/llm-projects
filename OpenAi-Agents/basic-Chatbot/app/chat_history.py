from app.llm_client_history import call_llm_with_history


def format_chat_history(history: list[dict[str, str]] | None) -> str:
    if not history:
        return "No Conversation yet"

    markdown_text = ""
    for message in history:
        role = message["role"]
        content = message["content"]

        if role == "user":
            markdown_text += f"**User:** {content}\n\n"
        elif role == "assistant":
            markdown_text += f"**Assistant:** {content}\n\n"
    return markdown_text.strip()


def chat_with_history(
    user_message: str,
    history: list[dict[str, str]] | None,
) -> tuple[str, str, list[dict[str, str]]]:
    if history is None:
        history = []
    else:
        history = list(history)

    if not user_message or not user_message.strip():
        return "", format_chat_history(history), history

    cleaned_message = user_message.strip()
    call_llm_with_history(cleaned_message, history)

    return "", format_chat_history(history), history


def clear_chat() -> tuple[str, str, list[dict[str, str]]]:
    empty_history: list[dict[str, str]] = []
    return "", format_chat_history(empty_history), empty_history
