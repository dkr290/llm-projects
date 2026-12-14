import gradio as gr
from app.research_assistent import generate_research_summary


def research_topic(topic: str) -> str:
    if not topic or not topic.strip():
        return "Please enter a topic to research"

    return generate_research_summary(topic)
demo = gr.Interface(
             fn = research_topic,
             inputs = gr.Textbox(
                 label="Enter a topic to research",
                 placeholder="Example: What is an AI agent",
                 lines=2,
             ),
             outputs=gr.Markdown(
                 label="Research Summary",

             ),
             title="AI research assistant",
             description=(
                 "Enter any topic and the AI will generate a beginner friendly "
                 "structured research summary"
             ),

 )


if __name__ == "__main__":
    demo.launch()
