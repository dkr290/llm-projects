# Prompt Director

A Gradio + LangChain GUI for turning reference images and natural-language scenarios into refined prompts using your Markdown system prompt library (FLUX, Qwen Image Edit, LTX, LTX Director, MiniMax H3, etc.).

Works out of the box with **LM Studio** (`http://localhost:1234/v1`) or any OpenAI-compatible API endpoint.

## Quick Start

1. Start **LM Studio** and enable its Local Server (default: `http://localhost:1234/v1`).
   - Load a **Vision (VLM)** model (e.g., Qwen2.5-VL, Qwen3-VL, Gemma 3) if you plan to upload images.
2. Run the app (optionally pointing `--prompts-dir` at any folder of `.md`/`.txt` system prompts):

```bash
uv run prompt-director --prompts-dir /path/to/your/system-prompts
```

3. Open the local URL shown in your terminal (default `http://127.0.0.1:7860`).

## Markdown Presets (No Strict Folder Structure)

Presets are plain `.md` (or `.txt`) files — there are no hardcoded built-in presets:

- **Save from the UI:** Paste or upload any `.md`/`.txt` system prompt under **System Prompt & Save as Preset (.md)**, enter a name, and click **Save as Preset (.md)**. It saves as `<presets-folder>/<name>.md` and immediately appears in the preset dropdown.
- **Load any existing folder:** Pass `--prompts-dir /any/path`, set `PROMPT_DIRECTOR_PROMPTS_DIR`, or change **Presets Folder** in the UI and click **Reload Folder**. All `.md`/`.txt` files are discovered recursively at any depth (skipping hidden files, `README.md`, `CAMERA-GUIDE.md`, and `LICENSE*`).
- **Default presets folder:** If no `--prompts-dir` is given, presets are saved to `.prompt-director/presets/`.

## Building a Standalone Binary / Windows `.exe` (PyInstaller)

You can compile `Prompt-Director` into a standalone executable that runs without installing Python or `uv` on the target machine:

```bash
uv run python scripts/build_binary.py
```

- **Output (default `--onedir`, recommended for fast startup):**
  - Windows: `dist/prompt-director/prompt-director.exe`
  - Linux / macOS: `dist/prompt-director/prompt-director`
- **Single-file executable (optional, slower startup):**
  ```bash
  uv run python scripts/build_binary.py --onefile
  ```
- **Platform notes:**
  - PyInstaller builds for the OS it runs on. Run the command on Windows (or Windows on ARM) to produce `prompt-director.exe`.
  - On **Windows on ARM**, an x64 `.exe` runs automatically via Prism emulation (and has full wheel compatibility for `pillow`/`numpy`/`pandas`).
  - Double-clicking the binary launches the local server and opens your browser automatically (pass `--no-browser` to disable auto-open).

## Project Structure

- `src/prompt_director/storage.py` — SQLite-backed **Projects → Conversations → Versions** history store (plus deduplicated image storage so saved conversations keep their reference images across restarts).
- `src/prompt_director/prompt_loader.py` — Discovers `SYSTEM_PROMPT*.md` files and `CAMERA-GUIDE.md`, and resolves `Auto` mode (`I2V`/`T2V` for video presets, `I2I`/`T2I` for image presets).
- `src/prompt_director/chain.py` — LangChain LCEL pipeline (`ChatOpenAI | StrOutputParser`), multimodal message builder, multi-turn revision helper (`SystemMessage`, `HumanMessage`, `AIMessage`), and `/models` discovery.
- `src/prompt_director/images.py` — Image resizing (Pillow) and base64 data URL encoding.
- `src/prompt_director/ui.py` — Gradio Blocks GUI with a collapsible left **Projects & History** sidebar (`gr.Sidebar`), multi-image upload, live streaming, iterative revisions, and a **Camera Guide** tab.
- `src/prompt_director/config.py` — Environment-configurable defaults (`PROMPT_DIRECTOR_BASE_URL`, `PROMPT_DIRECTOR_API_KEY`, `PROMPT_DIRECTOR_MODEL`, `PROMPT_DIRECTOR_PROMPTS_DIR`, `PROMPT_DIRECTOR_DATA_DIR`, `PROMPT_DIRECTOR_HOST`, `PROMPT_DIRECTOR_PORT`).
