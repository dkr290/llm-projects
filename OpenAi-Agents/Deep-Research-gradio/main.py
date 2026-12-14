"""Gradio entry point for the Deep-Research project.

Launches an interactive web UI backed by :class:`app.research_manager.ResearchManager`:

    planner -> parallel web searches -> writer -> streamed Markdown report

Usage:
    python main.py
"""

import gradio as gr

from app.research_manager import ResearchManager
from ui.styles import CSS, EXAMPLES, HEADER_HTML, JS


def build_ui() -> gr.Blocks:
    """Build the Deep-Research Gradio interface."""
    manager = ResearchManager()

    with gr.Blocks(title="Deep / Research") as ui:
        gr.HTML(HEADER_HTML)

        with gr.Row(elem_classes="dr-query-row"):
            query_textbox = gr.Textbox(
                placeholder="What topic would you like to research?",
                show_label=False,
                lines=1,
                scale=5,
                container=False,
                elem_id="dr-query",
            )
            run_button = gr.Button("Research", scale=1, elem_id="dr-run")

        gr.HTML('<div class="dr-examples-label">Try an example</div>')
        gr.Examples(
            examples=EXAMPLES,
            inputs=query_textbox,
            elem_id="dr-examples",
        )

        report = gr.Markdown(elem_id="dr-report")

        run_button.click(fn=manager.run, inputs=query_textbox, outputs=report)
        query_textbox.submit(fn=manager.run, inputs=query_textbox, outputs=report)

    return ui


demo = build_ui()

if __name__ == "__main__":
    demo.launch(
        theme=gr.themes.Base(),
        css=CSS,
        js=JS,
    )
