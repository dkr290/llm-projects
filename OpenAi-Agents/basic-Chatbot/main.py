from app.chat_history import chat_with_history, clear_chat
from gradio import gradio as gr

with gr.Blocks() as demo:
    gr.Markdown(
        "# AI Chatbot"
    )
    gr.Markdown(
        "Ask questions and chat with the AI assistanrt"
        "This version uses Markdown chat history to avoid gradio versions issues"
    )

    chat_display = gr.Markdown(
        value="No conversation yet",
        label="Conversation",
    )
    user_input = gr.Textbox(
        label="Your message",
        placeholder="Ask anything...",
        lines=2
    )
    send_button = gr.Button("Send")
    clear_button = gr.Button("Clear Conversation")

    state = gr.State([])
    send_button.click(
        fn=chat_with_history,
        inputs=[user_input, state],
        outputs=[user_input, chat_display, state],
    )
    clear_button.click(
        fn=clear_chat,
        outputs=[user_input, chat_display, state],
    )
if __name__ == "__main__":
    demo.launch()
