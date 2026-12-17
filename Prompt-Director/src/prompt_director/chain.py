from __future__ import annotations

from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import httpx
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_openai import ChatOpenAI

from prompt_director.images import encode_image_to_data_url


def list_available_models(base_url: str, api_key: str, timeout: float = 5.0) -> list[str]:
    """Query an OpenAI-compatible server (such as LM Studio) for loaded model IDs."""
    endpoint = f"{base_url.rstrip('/')}/models"
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

    response = httpx.get(endpoint, headers=headers, timeout=timeout)
    response.raise_for_status()
    payload = response.json()

    models = [item["id"] for item in payload.get("data", []) if isinstance(item, dict) and "id" in item]
    return sorted(models)


def build_multimodal_messages(
    system_prompt: str,
    scenario: str,
    preset_name: str,
    effective_mode: str,
    image_paths: Sequence[str | Path] | None = None,
    max_image_edge: int = 1024,
) -> list[BaseMessage]:
    """Build LangChain SystemMessage + multimodal HumanMessage for vision or text-only calls.

    The system prompt is sent verbatim so file-based SYSTEM_PROMPT.md rules are never overridden,
    while the mode label (e.g. I2V / T2V / I2I / T2I) is passed in the HumanMessage.
    """
    images = image_paths or []

    text_parts = [
        f"Mode: {effective_mode}",
        f"Preset: {preset_name}",
    ]
    if images:
        labels = ", ".join(f"Image {idx}" for idx in range(1, len(images) + 1))
        text_parts.append(f"Attached Reference Images ({len(images)}): {labels}")
    text_parts.append(f"\nScenario:\n{scenario.strip()}")

    content: list[str | dict[str, Any]] = [{"type": "text", "text": "\n".join(text_parts)}]

    for idx, img_path in enumerate(images, start=1):
        data_url = encode_image_to_data_url(img_path, max_edge=max_image_edge)
        content.append({"type": "text", "text": f"[Image {idx}]"})
        content.append({"type": "image_url", "image_url": {"url": data_url}})

    return [
        SystemMessage(content=system_prompt.strip()),
        HumanMessage(content=content),
    ]


def append_revision_turn(
    messages: Sequence[BaseMessage],
    previous_output: str,
    revision_instruction: str,
    system_prompt: str | None = None,
) -> list[BaseMessage]:
    """Extend a LangChain message history with the previous AIMessage and a new revision HumanMessage."""
    updated: list[BaseMessage] = list(messages)
    if system_prompt and updated and isinstance(updated[0], SystemMessage):
        updated[0] = SystemMessage(content=system_prompt.strip())

    if previous_output.strip():
        updated.append(AIMessage(content=previous_output.strip()))
    updated.append(HumanMessage(content=revision_instruction.strip()))
    return updated


def stream_messages(
    *,
    base_url: str,
    api_key: str,
    model: str,
    temperature: float,
    messages: Sequence[BaseMessage],
) -> Iterator[str]:
    """Stream text from a LangChain LCEL chain (ChatOpenAI | StrOutputParser)."""
    llm = ChatOpenAI(
        base_url=base_url.strip(),
        api_key=api_key.strip() or "lm-studio",
        model=model.strip(),
        temperature=temperature,
    )

    # LCEL pipeline: ChatOpenAI yields AIMessageChunk objects; StrOutputParser extracts text.
    chain = llm | StrOutputParser()
    yield from chain.stream(list(messages))
