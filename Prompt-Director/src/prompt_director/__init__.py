from __future__ import annotations

import argparse

import gradio as gr

from prompt_director.config import CONFIG
from prompt_director.ui import create_app


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prompt Director — Gradio + LangChain prompt assistant")
    parser.add_argument(
        "--prompts-dir",
        default=CONFIG.prompts_dir,
        help="Path to a folder containing system prompt .md/.txt files (or set PROMPT_DIRECTOR_PROMPTS_DIR).",
    )
    parser.add_argument(
        "--data-dir",
        default=CONFIG.data_dir,
        help="Directory for persistent Projects & Conversations SQLite history (default: .prompt-director).",
    )
    parser.add_argument("--host", default=CONFIG.server_host, help="Server host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=CONFIG.server_port, help="Server port (default: 7860)")
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not automatically open the UI in the default web browser.",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    app = create_app(prompts_dir=args.prompts_dir, data_dir=args.data_dir)
    app.launch(
        server_name=args.host,
        server_port=args.port,
        theme=gr.themes.Soft(),
        inbrowser=not args.no_browser,
    )


if __name__ == "__main__":
    main()
