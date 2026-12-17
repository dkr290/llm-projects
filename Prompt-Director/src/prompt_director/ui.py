from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import gradio as gr
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from prompt_director.chain import (
    append_revision_turn,
    build_multimodal_messages,
    list_available_models,
    stream_messages,
)
from prompt_director.config import CONFIG
from prompt_director.prompt_loader import (
    MODE_AUTO,
    TASK_MODES,
    PromptPreset,
    format_preset_label,
    load_prompts_from_dir,
    resolve_effective_mode,
    resolve_presets_dir,
    save_preset_markdown,
)
from prompt_director.storage import ConversationRecord, HistoryStore, PromptVersion

_EMPTY_CAMERA_GUIDE = (
    "No `CAMERA-GUIDE.md` found in the active prompts folder. "
    "Point **Prompts Folder** to a directory containing `CAMERA-GUIDE.md` and click **Reload Prompts**."
)


def _normalize_file_paths(files: list[str] | str | None) -> list[str]:
    if not files:
        return []
    if isinstance(files, str):
        return [files]
    return [f for f in files if f]


def _update_gallery(files: list[str] | str | None) -> list[tuple[str, str]]:
    paths = _normalize_file_paths(files)
    return [(path, f"Image {idx}") for idx, path in enumerate(paths, start=1)]


def _format_history_markdown(versions: list[PromptVersion]) -> str:
    if not versions:
        return "_No versions in this conversation yet._"
    blocks = []
    for idx, version in enumerate(versions, start=1):
        blocks.append(f"### Version {idx} — {version.label}\n\n```text\n{version.prompt}\n```")
    return "\n\n---\n\n".join(reversed(blocks))


def _project_choices(store: HistoryStore) -> list[tuple[str, str]]:
    return [(proj.name, proj.id) for proj in store.list_projects()]


def _conversation_choices(store: HistoryStore, project_id: str | None) -> list[tuple[str, str]]:
    if not project_id:
        return []
    convs = store.list_conversations(project_id)
    return [(f"{conv.title}  [{conv.preset_name}]", conv.id) for conv in convs]


def _rebuild_messages_for_conversation(conv: ConversationRecord, max_image_edge: int) -> list[BaseMessage]:
    messages = build_multimodal_messages(
        system_prompt=conv.system_prompt,
        scenario=conv.scenario,
        preset_name=conv.preset_name,
        effective_mode=conv.effective_mode,
        image_paths=conv.image_paths,
        max_image_edge=max_image_edge,
    )
    for idx in range(1, len(conv.versions)):
        prev_prompt = conv.versions[idx - 1].prompt
        instruction = conv.versions[idx].instruction
        if prev_prompt:
            messages.append(AIMessage(content=prev_prompt))
        if instruction:
            messages.append(HumanMessage(content=instruction))
    return messages


def _resolve_model_id(base_url: str, api_key: str, llm_model: str) -> tuple[str | None, str | None]:
    model_id = (llm_model or "").strip()
    if model_id:
        return model_id, None
    try:
        discovered = list_available_models(base_url=base_url, api_key=api_key)
    except Exception as exc:
        return None, (
            f"No model selected and failed to auto-detect from `{base_url}`: {exc}\n\n"
            "Make sure LM Studio's local server is running, or enter a model name in Connection Settings."
        )
    if not discovered:
        return None, (
            "No model is loaded on the server. Load a model (use a Vision/VLM model if uploading images) "
            "and click **Refresh Models**."
        )
    return discovered[0], None


def _on_preset_change(
    preset_name: str | None,
    presets_map: dict[str, PromptPreset],
) -> tuple[str, str, str]:
    if not preset_name:
        return "", "", "No preset selected — paste or upload a system prompt below and click **Save as Preset (.md)**."
    preset = presets_map.get(preset_name)
    if not preset:
        return "", "", f"Preset `{preset_name}` not found."
    return (
        preset.content,
        preset.path.stem,
        f"Loaded preset **{preset.label}** ({preset.kind}) from `{preset.path}`.",
    )


def _reload_prompts_dir(
    prompts_dir_text: str,
    current_preset: str | None,
) -> tuple[dict[str, PromptPreset], gr.Dropdown, str, str, str, str]:
    path = Path(prompts_dir_text.strip()).expanduser().resolve() if prompts_dir_text.strip() else None
    if path is None:
        return {}, gr.Dropdown(choices=[], value=None), "", "", _EMPTY_CAMERA_GUIDE, "Enter a presets folder path."

    presets_map, camera_guide = load_prompts_from_dir(path)
    choices = list(presets_map.keys())
    selected = current_preset if (current_preset and current_preset in presets_map) else (choices[0] if choices else None)
    prompt_text = presets_map[selected].content if selected else ""
    preset_name_text = presets_map[selected].path.stem if selected else ""
    guide_md = camera_guide or _EMPTY_CAMERA_GUIDE

    if choices:
        status = f"Loaded **{len(choices)}** Markdown preset(s) from `{path}`."
    else:
        status = (
            f"No `.md`/`.txt` presets found in `{path}` yet. "
            "Paste or upload a system prompt below and click **Save as Preset (.md)**."
        )

    return (
        presets_map,
        gr.Dropdown(choices=choices, value=selected),
        prompt_text,
        preset_name_text,
        guide_md,
        status,
    )


def _upload_custom_system_prompt(file_path: str | None) -> tuple[str, str, str]:
    if not file_path:
        return gr.skip(), gr.skip(), "No system prompt file selected."
    src = Path(file_path)
    try:
        content = src.read_text(encoding="utf-8").strip()
    except Exception as exc:
        return gr.skip(), gr.skip(), f"Failed to read system prompt file: {exc}"
    return (
        content,
        src.stem,
        f"Loaded `{src.name}` into editor. Click **Save as Preset (.md)** to save it to your presets folder.",
    )


def _save_preset_file(
    prompts_dir_text: str,
    preset_name: str,
    system_prompt: str,
) -> tuple[dict[str, PromptPreset], gr.Dropdown, str, str]:
    if not prompts_dir_text.strip():
        return gr.skip(), gr.skip(), gr.skip(), "Set a **Presets Folder** path before saving."
    if not preset_name.strip():
        return gr.skip(), gr.skip(), gr.skip(), "Enter a name in **Preset Name** before saving."

    target_dir = Path(prompts_dir_text.strip()).expanduser().resolve()
    try:
        saved_path = save_preset_markdown(target_dir, preset_name, system_prompt)
    except Exception as exc:
        return gr.skip(), gr.skip(), gr.skip(), f"Could not save preset: {exc}"

    presets_map, camera_guide = load_prompts_from_dir(target_dir)
    choices = list(presets_map.keys())
    saved_label = format_preset_label(saved_path, target_dir)
    selected = saved_label if saved_label in presets_map else (choices[0] if choices else None)
    return (
        presets_map,
        gr.Dropdown(choices=choices, value=selected),
        camera_guide or _EMPTY_CAMERA_GUIDE,
        f"Saved preset to `{saved_path}`.",
    )


def _refresh_models(base_url: str, api_key: str, current_model: str) -> tuple[gr.Dropdown, str]:
    try:
        models = list_available_models(base_url=base_url, api_key=api_key)
    except Exception as exc:
        return gr.Dropdown(), f"Could not fetch models from `{base_url}`: {exc}"

    if not models:
        return gr.Dropdown(choices=[]), (
            f"Connected to `{base_url}`, but no models are currently loaded. "
            "Load a model in LM Studio and click Refresh."
        )

    selected = current_model if current_model in models else models[0]
    return (
        gr.Dropdown(choices=models, value=selected),
        f"Loaded {len(models)} model(s) from `{base_url}`. Selected: `{selected}`.",
    )


def create_app(prompts_dir: str | None = None, data_dir: str | None = None) -> gr.Blocks:
    resolved_data_dir = data_dir if data_dir is not None else CONFIG.data_dir
    store = HistoryStore(resolved_data_dir)
    default_project = store.ensure_default_project()
    initial_project_choices = _project_choices(store)
    initial_conv_choices = _conversation_choices(store, default_project.id)

    active_presets_dir = resolve_presets_dir(
        prompts_dir if prompts_dir is not None else CONFIG.prompts_dir,
        fallback_data_dir=resolved_data_dir,
    )
    initial_presets, initial_camera_guide = load_prompts_from_dir(active_presets_dir)
    preset_choices = list(initial_presets.keys())
    initial_preset = preset_choices[0] if preset_choices else None
    initial_system_prompt = initial_presets[initial_preset].content if initial_preset else ""
    initial_preset_stem = initial_presets[initial_preset].path.stem if initial_preset else ""
    initial_dir_str = str(active_presets_dir)

    def on_project_change(project_id: str) -> tuple[gr.Radio, str | None, str]:
        choices = _conversation_choices(store, project_id)
        return (
            gr.Radio(choices=choices, value=None),
            None,
            f"Switched project ({len(choices)} saved conversation(s)).",
        )

    def on_create_project(
        new_project_name: str,
        current_project_id: str,
    ) -> tuple[gr.Dropdown, str, gr.Radio, str | None, str]:
        clean = (new_project_name or "").strip()
        if not clean:
            return (
                gr.Dropdown(),
                "",
                gr.Radio(),
                gr.skip(),
                "Enter a project name first.",
            )
        project = store.create_project(clean)
        proj_choices = _project_choices(store)
        conv_choices = _conversation_choices(store, project.id)
        return (
            gr.Dropdown(choices=proj_choices, value=project.id),
            "",
            gr.Radio(choices=conv_choices, value=None),
            None,
            f"Active project: **{project.name}**.",
        )

    def on_delete_project(
        project_id: str,
    ) -> tuple[gr.Dropdown, gr.Radio, str | None, str]:
        fallback = store.delete_project(project_id)
        proj_choices = _project_choices(store)
        conv_choices = _conversation_choices(store, fallback.id)
        return (
            gr.Dropdown(choices=proj_choices, value=fallback.id),
            gr.Radio(choices=conv_choices, value=None),
            None,
            f"Deleted project. Switched to **{fallback.name}**.",
        )

    def on_select_conversation(
        conversation_id: str | None,
        presets_map: dict[str, PromptPreset],
        max_image_edge: int,
    ) -> tuple[
        str | None,
        str,
        str,
        list[str] | None,
        list[tuple[str, str]],
        str,
        str,
        str,
        str,
        list[BaseMessage],
        list[PromptVersion],
        str,
        str,
    ]:
        if not conversation_id:
            return (
                None,
                gr.skip(),
                gr.skip(),
                gr.skip(),
                gr.skip(),
                gr.skip(),
                gr.skip(),
                gr.skip(),
                gr.skip(),
                gr.skip(),
                gr.skip(),
                gr.skip(),
                "No conversation selected.",
            )

        conv = store.get_conversation(conversation_id)
        if not conv:
            return (
                None,
                gr.skip(),
                gr.skip(),
                gr.skip(),
                gr.skip(),
                gr.skip(),
                gr.skip(),
                gr.skip(),
                gr.skip(),
                [],
                [],
                _format_history_markdown([]),
                "Conversation not found.",
            )

        preset_value = conv.preset_name if conv.preset_name in presets_map else gr.skip()
        mode_value = conv.task_mode if conv.task_mode in TASK_MODES else MODE_AUTO
        gallery = [(p, f"Image {idx}") for idx, p in enumerate(conv.image_paths, start=1)]
        latest_output = conv.versions[-1].prompt if conv.versions else ""
        rebuilt_messages = _rebuild_messages_for_conversation(conv, int(max_image_edge))

        return (
            conv.id,
            preset_value,
            mode_value,
            conv.image_paths or None,
            gallery,
            conv.scenario,
            conv.system_prompt,
            latest_output,
            "",
            rebuilt_messages,
            conv.versions,
            _format_history_markdown(conv.versions),
            f"Loaded **{conv.title}** ({len(conv.versions)} version(s), {len(conv.image_paths)} image(s)).",
        )

    def on_new_conversation() -> tuple[
        gr.Radio,
        str | None,
        None,
        list[tuple[str, str]],
        str,
        str,
        str,
        list[BaseMessage],
        list[PromptVersion],
        str,
        str,
    ]:
        return (
            gr.Radio(value=None),
            None,
            None,
            [],
            "",
            "",
            "",
            [],
            [],
            _format_history_markdown([]),
            "Started a new conversation.",
        )

    def on_delete_conversation(
        project_id: str,
        conversation_id: str | None,
    ) -> tuple[
        gr.Radio,
        str | None,
        None,
        list[tuple[str, str]],
        str,
        str,
        str,
        list[BaseMessage],
        list[PromptVersion],
        str,
        str,
    ]:
        if conversation_id:
            store.delete_conversation(conversation_id)
        choices = _conversation_choices(store, project_id)
        return (
            gr.Radio(choices=choices, value=None),
            None,
            None,
            [],
            "",
            "",
            "",
            [],
            [],
            _format_history_markdown([]),
            "Deleted conversation." if conversation_id else "No conversation selected to delete.",
        )

    def on_generate_prompt(
        project_id: str,
        preset_name: str,
        task_mode: str,
        uploaded_files: list[str] | str | None,
        scenario: str,
        system_prompt: str,
        base_url: str,
        api_key: str,
        llm_model: str,
        temperature: float,
        max_image_edge: int,
        presets_map: dict[str, PromptPreset],
    ) -> Iterator[
        tuple[
            str,
            str,
            list[BaseMessage],
            list[PromptVersion],
            str,
            str | None,
            gr.Radio,
        ]
    ]:
        if not scenario or not scenario.strip():
            yield (
                "",
                "Please enter a scenario description before generating.",
                [],
                [],
                _format_history_markdown([]),
                None,
                gr.Radio(),
            )
            return

        if not system_prompt or not system_prompt.strip():
            yield (
                "",
                "System Prompt is empty. Select a preset, or paste/upload a system prompt below.",
                [],
                [],
                _format_history_markdown([]),
                None,
                gr.Radio(),
            )
            return

        effective_preset_name = preset_name or "Custom"

        model_id, err = _resolve_model_id(base_url, api_key, llm_model)
        if err or not model_id:
            yield (
                "",
                err or "No model available.",
                [],
                [],
                _format_history_markdown([]),
                None,
                gr.Radio(),
            )
            return

        image_paths = _normalize_file_paths(uploaded_files)
        preset = presets_map.get(effective_preset_name)
        kind = preset.kind if preset else "image"
        effective_mode = resolve_effective_mode(task_mode, kind, has_images=bool(image_paths))
        mode_display = f"Auto → {effective_mode}" if task_mode == MODE_AUTO else effective_mode

        messages = build_multimodal_messages(
            system_prompt=system_prompt,
            scenario=scenario,
            preset_name=effective_preset_name,
            effective_mode=effective_mode,
            image_paths=image_paths,
            max_image_edge=int(max_image_edge),
        )

        image_note = f"with {len(image_paths)} image(s)" if image_paths else "text-only"
        yield (
            "",
            f"Generating **{effective_preset_name}** (`{mode_display}`) using `{model_id}` ({image_note})...",
            messages,
            [],
            _format_history_markdown([]),
            None,
            gr.Radio(),
        )

        accumulated = ""
        try:
            for chunk in stream_messages(
                base_url=base_url,
                api_key=api_key,
                model=model_id,
                temperature=temperature,
                messages=messages,
            ):
                accumulated += chunk
                yield (
                    accumulated,
                    f"Streaming from `{model_id}`...",
                    messages,
                    [],
                    _format_history_markdown([]),
                    None,
                    gr.Radio(),
                )
        except Exception as exc:
            yield (
                accumulated,
                f"Generation error: {exc}",
                messages,
                [],
                _format_history_markdown([]),
                None,
                gr.Radio(),
            )
            return

        final_text = accumulated.strip()
        initial_version = PromptVersion(
            label=f"{effective_preset_name} ({effective_mode})",
            prompt=final_text,
            instruction="",
        )
        saved_conv = store.create_conversation(
            project_id=project_id,
            preset_name=effective_preset_name,
            task_mode=task_mode,
            effective_mode=effective_mode,
            system_prompt=system_prompt,
            scenario=scenario,
            image_paths=image_paths,
            initial_version=initial_version,
        )
        conv_choices = _conversation_choices(store, project_id)
        yield (
            final_text,
            f"Saved **{saved_conv.title}** using `{model_id}` (**{effective_preset_name}** · `{mode_display}`).",
            messages,
            saved_conv.versions,
            _format_history_markdown(saved_conv.versions),
            saved_conv.id,
            gr.Radio(choices=conv_choices, value=saved_conv.id),
        )

    def on_revise_prompt(
        project_id: str,
        active_conv_id: str | None,
        revision_instruction: str,
        previous_output: str,
        system_prompt: str,
        base_url: str,
        api_key: str,
        llm_model: str,
        temperature: float,
        messages: list[BaseMessage],
        versions: list[PromptVersion],
    ) -> Iterator[
        tuple[
            str,
            str,
            str,
            list[BaseMessage],
            list[PromptVersion],
            str,
            gr.Radio,
        ]
    ]:
        if not messages or not previous_output.strip():
            yield (
                previous_output,
                revision_instruction,
                "Generate or select a conversation first before requesting a revision.",
                messages,
                versions,
                _format_history_markdown(versions),
                gr.Radio(),
            )
            return

        if not revision_instruction or not revision_instruction.strip():
            yield (
                previous_output,
                revision_instruction,
                "Enter a follow-up revision instruction (e.g. 'make it shorter, slower dolly, no music').",
                messages,
                versions,
                _format_history_markdown(versions),
                gr.Radio(),
            )
            return

        model_id, err = _resolve_model_id(base_url, api_key, llm_model)
        if err or not model_id:
            yield (
                previous_output,
                revision_instruction,
                err or "No model available.",
                messages,
                versions,
                _format_history_markdown(versions),
                gr.Radio(),
            )
            return

        updated_messages = append_revision_turn(
            messages=messages,
            previous_output=previous_output,
            revision_instruction=revision_instruction,
            system_prompt=system_prompt,
        )

        yield (
            "",
            revision_instruction,
            f"Revising prompt (version {len(versions) + 1}) using `{model_id}`...",
            updated_messages,
            versions,
            _format_history_markdown(versions),
            gr.Radio(),
        )

        accumulated = ""
        try:
            for chunk in stream_messages(
                base_url=base_url,
                api_key=api_key,
                model=model_id,
                temperature=temperature,
                messages=updated_messages,
            ):
                accumulated += chunk
                yield (
                    accumulated,
                    revision_instruction,
                    f"Streaming revision from `{model_id}`...",
                    updated_messages,
                    versions,
                    _format_history_markdown(versions),
                    gr.Radio(),
                )
        except Exception as exc:
            yield (
                accumulated or previous_output,
                revision_instruction,
                f"Revision error: {exc}",
                messages,
                versions,
                _format_history_markdown(versions),
                gr.Radio(),
            )
            return

        final_text = accumulated.strip()
        new_version = PromptVersion(
            label=f"Revision: {revision_instruction.strip()[:60]}",
            prompt=final_text,
            instruction=revision_instruction.strip(),
        )

        new_versions = [*versions, new_version]
        conv_radio_update = gr.Radio()
        if active_conv_id:
            updated_conv = store.append_version(
                active_conv_id,
                new_version=new_version,
                system_prompt=system_prompt,
            )
            if updated_conv:
                new_versions = updated_conv.versions
                conv_choices = _conversation_choices(store, project_id)
                conv_radio_update = gr.Radio(choices=conv_choices, value=updated_conv.id)

        yield (
            final_text,
            "",
            f"Revision saved using `{model_id}` (version {len(new_versions)}).",
            updated_messages,
            new_versions,
            _format_history_markdown(new_versions),
            conv_radio_update,
        )

    with gr.Blocks(title="Prompt Director") as demo:
        presets_state = gr.State(value=initial_presets)
        messages_state = gr.State(value=[])
        versions_state = gr.State(value=[])
        active_conv_state = gr.State(value=None)

        # Collapsible Left Sidebar: Projects -> Conversations
        with gr.Sidebar(label="Projects & History", position="left", open=True, width=320):
            gr.Markdown("### Projects")
            project_dropdown = gr.Dropdown(
                label="Active Project",
                choices=initial_project_choices,
                value=default_project.id,
                interactive=True,
            )
            with gr.Row():
                new_project_input = gr.Textbox(
                    label="New Project",
                    placeholder="e.g. Sci-Fi Short",
                    show_label=False,
                    scale=3,
                )
                create_project_btn = gr.Button("+ Add", size="sm", scale=1)

            gr.Markdown("### Conversations")
            new_conv_btn = gr.Button("+ New Conversation", variant="primary", size="sm")
            conversation_list = gr.Radio(
                label="Saved Conversations",
                choices=initial_conv_choices,
                value=None,
                interactive=True,
            )
            with gr.Row():
                delete_conv_btn = gr.Button("Delete Conv", variant="stop", size="sm")
                delete_project_btn = gr.Button("Delete Project", size="sm")

        gr.Markdown(
            "# Prompt Director\n"
            "Upload one or more reference images (optional), pick a system prompt preset, "
            "describe your scenario, and iteratively refine prompts via LangChain + LM Studio."
        )

        with gr.Tabs():
            with gr.Tab("Prompt Director"):
                with gr.Row():
                    with gr.Column(scale=5):
                        with gr.Row():
                            preset_dropdown = gr.Dropdown(
                                label="System Prompt Preset",
                                choices=preset_choices,
                                value=initial_preset,
                                interactive=True,
                                scale=3,
                            )
                            mode_dropdown = gr.Dropdown(
                                label="Task Mode",
                                choices=TASK_MODES,
                                value=MODE_AUTO,
                                interactive=True,
                                scale=1,
                            )

                        image_upload = gr.File(
                            label="Reference Image(s) (Optional — labeled Image 1, Image 2, ...)",
                            file_count="multiple",
                            file_types=["image"],
                            type="filepath",
                        )
                        image_gallery = gr.Gallery(
                            label="Uploaded Images Preview",
                            columns=3,
                            height=180,
                            object_fit="contain",
                        )

                        scenario_input = gr.Textbox(
                            label="Scenario",
                            placeholder=(
                                "Describe your scenario or edit. Example:\n"
                                "Image 1 is our character. 6 seconds, slow dolly-in as she turns toward "
                                "the rain-streaked window and smiles. Quiet rain ambience, no music."
                            ),
                            lines=5,
                        )

                        with gr.Row():
                            generate_btn = gr.Button("Generate Refined Prompt", variant="primary", scale=3)
                            clear_btn = gr.Button("Clear", variant="secondary", scale=1)

                        with gr.Row():
                            revision_input = gr.Textbox(
                                label="Follow-up / Revise Current Prompt",
                                placeholder="e.g., Make it shorter, slower dolly, remove background music...",
                                lines=2,
                                scale=4,
                            )
                            revise_btn = gr.Button("Revise", variant="secondary", scale=1)

                        with gr.Accordion("System Prompt & Save as Preset (.md)", open=not bool(preset_choices)):
                            system_prompt_input = gr.Textbox(
                                label="System Prompt",
                                value=initial_system_prompt,
                                placeholder="Paste a system prompt or upload a .md/.txt file below, then click Save as Preset (.md)...",
                                lines=12,
                            )
                            with gr.Row():
                                save_preset_name_input = gr.Textbox(
                                    label="Preset Name",
                                    value=initial_preset_stem,
                                    placeholder="e.g. qwen-edit-2.1 or ltx-director",
                                    scale=3,
                                )
                                save_preset_btn = gr.Button("Save as Preset (.md)", variant="primary", scale=2)
                                reset_prompt_btn = gr.Button("Reset", scale=1)
                            custom_prompt_upload = gr.File(
                                label="Upload System Prompt File (.md / .txt)",
                                file_count="single",
                                file_types=[".md", ".txt"],
                                type="filepath",
                            )

                        with gr.Accordion("Presets Folder", open=False):
                            with gr.Row():
                                prompts_dir_input = gr.Textbox(
                                    label="Presets Folder (scans any .md / .txt files recursively)",
                                    value=initial_dir_str,
                                    placeholder="/path/to/your/system-prompts",
                                    scale=4,
                                )
                                reload_prompts_btn = gr.Button("Reload Folder", scale=1)

                        with gr.Accordion("Connection & LLM Settings (LM Studio / OpenAI-compatible)", open=False):
                            base_url_input = gr.Textbox(
                                label="API Base URL",
                                value=CONFIG.base_url,
                                placeholder="http://localhost:1234/v1",
                            )
                            api_key_input = gr.Textbox(
                                label="API Key",
                                value=CONFIG.api_key,
                                type="password",
                            )
                            with gr.Row():
                                llm_model_dropdown = gr.Dropdown(
                                    label="LLM / VLM Model ID (leave blank to auto-detect first loaded model)",
                                    choices=[CONFIG.default_model] if CONFIG.default_model else [],
                                    value=CONFIG.default_model or None,
                                    allow_custom_value=True,
                                    scale=4,
                                )
                                refresh_models_btn = gr.Button("Refresh Models", scale=1)
                            with gr.Row():
                                temperature_slider = gr.Slider(
                                    label="Temperature",
                                    minimum=0.0,
                                    maximum=1.5,
                                    step=0.05,
                                    value=CONFIG.default_temperature,
                                )
                                max_image_edge_slider = gr.Slider(
                                    label="Max Image Size (px)",
                                    minimum=512,
                                    maximum=2048,
                                    step=128,
                                    value=CONFIG.default_max_image_edge,
                                )

                    with gr.Column(scale=5):
                        output_prompt = gr.Textbox(
                            label="Refined Prompt",
                            lines=18,
                            buttons=["copy"],
                            placeholder="Your refined prompt will stream here...",
                        )
                        initial_source_msg = (
                            f"Loaded **{len(preset_choices)}** Markdown preset(s) from `{active_presets_dir}`."
                            if preset_choices
                            else f"No presets in `{active_presets_dir}` yet — paste/upload a system prompt and click **Save as Preset (.md)**, or point **Presets Folder** to an existing directory."
                        )
                        status_box = gr.Markdown(
                            value=(
                                f"{initial_source_msg} History stored in `{store.db_path}`."
                            )
                        )
                        with gr.Accordion("Revision History", open=False):
                            history_markdown = gr.Markdown(value=_format_history_markdown([]))

            with gr.Tab("Camera Guide"):
                camera_guide_markdown = gr.Markdown(
                    value=initial_camera_guide or _EMPTY_CAMERA_GUIDE
                )

        # Sidebar events (Projects & Conversations)
        project_dropdown.change(
            fn=on_project_change,
            inputs=[project_dropdown],
            outputs=[conversation_list, active_conv_state, status_box],
        )

        create_project_btn.click(
            fn=on_create_project,
            inputs=[new_project_input, project_dropdown],
            outputs=[
                project_dropdown,
                new_project_input,
                conversation_list,
                active_conv_state,
                status_box,
            ],
        )

        delete_project_btn.click(
            fn=on_delete_project,
            inputs=[project_dropdown],
            outputs=[project_dropdown, conversation_list, active_conv_state, status_box],
        )

        conversation_list.change(
            fn=on_select_conversation,
            inputs=[conversation_list, presets_state, max_image_edge_slider],
            outputs=[
                active_conv_state,
                preset_dropdown,
                mode_dropdown,
                image_upload,
                image_gallery,
                scenario_input,
                system_prompt_input,
                output_prompt,
                revision_input,
                messages_state,
                versions_state,
                history_markdown,
                status_box,
            ],
        )

        new_conv_btn.click(
            fn=on_new_conversation,
            outputs=[
                conversation_list,
                active_conv_state,
                image_upload,
                image_gallery,
                scenario_input,
                revision_input,
                output_prompt,
                messages_state,
                versions_state,
                history_markdown,
                status_box,
            ],
        )

        delete_conv_btn.click(
            fn=on_delete_conversation,
            inputs=[project_dropdown, active_conv_state],
            outputs=[
                conversation_list,
                active_conv_state,
                image_upload,
                image_gallery,
                scenario_input,
                revision_input,
                output_prompt,
                messages_state,
                versions_state,
                history_markdown,
                status_box,
            ],
        )

        # Prompt & LLM events
        image_upload.change(
            fn=_update_gallery,
            inputs=[image_upload],
            outputs=[image_gallery],
        )

        preset_dropdown.change(
            fn=_on_preset_change,
            inputs=[preset_dropdown, presets_state],
            outputs=[system_prompt_input, save_preset_name_input, status_box],
        )

        reset_prompt_btn.click(
            fn=_on_preset_change,
            inputs=[preset_dropdown, presets_state],
            outputs=[system_prompt_input, save_preset_name_input, status_box],
        )

        save_preset_btn.click(
            fn=_save_preset_file,
            inputs=[prompts_dir_input, save_preset_name_input, system_prompt_input],
            outputs=[presets_state, preset_dropdown, camera_guide_markdown, status_box],
        )

        reload_prompts_btn.click(
            fn=_reload_prompts_dir,
            inputs=[prompts_dir_input, preset_dropdown],
            outputs=[
                presets_state,
                preset_dropdown,
                system_prompt_input,
                save_preset_name_input,
                camera_guide_markdown,
                status_box,
            ],
        )

        custom_prompt_upload.change(
            fn=_upload_custom_system_prompt,
            inputs=[custom_prompt_upload],
            outputs=[system_prompt_input, save_preset_name_input, status_box],
        )

        refresh_models_btn.click(
            fn=_refresh_models,
            inputs=[base_url_input, api_key_input, llm_model_dropdown],
            outputs=[llm_model_dropdown, status_box],
        )

        generate_btn.click(
            fn=on_generate_prompt,
            inputs=[
                project_dropdown,
                preset_dropdown,
                mode_dropdown,
                image_upload,
                scenario_input,
                system_prompt_input,
                base_url_input,
                api_key_input,
                llm_model_dropdown,
                temperature_slider,
                max_image_edge_slider,
                presets_state,
            ],
            outputs=[
                output_prompt,
                status_box,
                messages_state,
                versions_state,
                history_markdown,
                active_conv_state,
                conversation_list,
            ],
        )

        revise_btn.click(
            fn=on_revise_prompt,
            inputs=[
                project_dropdown,
                active_conv_state,
                revision_input,
                output_prompt,
                system_prompt_input,
                base_url_input,
                api_key_input,
                llm_model_dropdown,
                temperature_slider,
                messages_state,
                versions_state,
            ],
            outputs=[
                output_prompt,
                revision_input,
                status_box,
                messages_state,
                versions_state,
                history_markdown,
                conversation_list,
            ],
        )

        clear_btn.click(
            fn=on_new_conversation,
            outputs=[
                conversation_list,
                active_conv_state,
                image_upload,
                image_gallery,
                scenario_input,
                revision_input,
                output_prompt,
                messages_state,
                versions_state,
                history_markdown,
                status_box,
            ],
        )

    return demo
