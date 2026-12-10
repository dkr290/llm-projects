import json
from config.check_model import of_get_client_and_model
from prompt.prompt import of_generate_response
import gradio as gr

def generate_llm_response(user_text) -> str:


    # Validate input.
    if not user_text or not user_text.strip():
        return "Please enter some text."



    client, model, provider = of_get_client_and_model()
    prompt = of_generate_response(user_text)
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
                        "text": "You are an expert information extraction system.",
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

    output = response.output_text

    try:
        parsed_json = json.loads(output)
        formatted_json = json.dumps(parsed_json,indent=4)
        return formatted_json
    except Exception as error:
        return(
        "JSON parsing failed.\n\n"
        f"Error: {error}\n\n"
        f"Raw AI Output: {output}"
        )




with gr.Blocks() as demo:
    gr.Markdown(
        """
        # AI Output Formatter

        Convert unstructured AI output into structured JSON.
       """

    )
    user_input = gr.Textbox(
            label="Enter Unstructured Text",

            placeholder=(
                "Example: Customer John Smith reported "
                "payment issue while purchasing premium subscription."
            ),

            lines=8,
        )

    generate_button = gr.Button(
            "Generate Structured Output"
        )

    output = gr.Code(
            label="Structured JSON Output",

            language="json",
        )

        # Run format_output() when button clicked.
    generate_button.click(
            fn=generate_llm_response,
            inputs=user_input,
            outputs=output,
        )


if __name__ == "__main__":
    demo.launch()
