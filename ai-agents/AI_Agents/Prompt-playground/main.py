from config.check_model import get_client_and_model
from prompt.prompt import generate_response
import gradio as gr

def generate_llm_response(topic,prompt_style) -> str:

    if not topic or not topic.strip():
         return "Please enter a topic."

    client, model, provider = get_client_and_model()
    prompt = generate_response(topic,prompt_style)
    print(f"Using: {provider}")
    print(f"Model: {model}")
    response = client.responses.create(
        model=model,

        input=[
            {
                "role": "system",
                "content": [
                    {
                        "type": "input_text",
                        "text": "You are a highly skilled AI teacher.",
                    },
                ],
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": prompt,
                    },
                ],
            },
        ],
    )
    print("\n=== Token Usage ===")
    if response.usage:
        print(f"Input tokens: {response.usage.input_tokens}")
        print(f"Output tokens: {response.usage.output_tokens}")
        print(f"Total tokens: {response.usage.total_tokens}")

    return response.output_text


with gr.Blocks() as demo:
    gr.Markdown(
        """
       # Prompt Playground

       Experiment with different prompting styles
       and compare AI outputs.
       """

    )
    topic_input = gr.Textbox(
            label="Enter Topic",

            placeholder=(
                "Example: What is an AI Agent?"
            ),

            lines=3,
        )

    prompt_style = gr.Dropdown(
            choices=[
                "Simple",
                "Beginner Friendly",
                "Expert Level",
                "Step-by-Step",
            ],

            label="Select Prompt Style",

            value="Simple",
        )
    generate_btn = gr.Button("Generate Response")

    output = gr.Markdown(
            label="AI Response"
        )
    generate_btn.click(
        fn=generate_llm_response,
        inputs=[topic_input,prompt_style],
        outputs=output
    )

if __name__ == "__main__":
    demo.launch()
