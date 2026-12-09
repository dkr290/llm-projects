from app.llm_client import get_client_and_model
from app.prompt import build_email_prompt


def generate_email(email_type: str,tone: str,purpose: str,additional_context: str) -> str:
    if not purpose.strip():
        return "Please enter the purpose of this email"
    prompt = build_email_prompt(email_type,tone,purpose,additional_context)
    client ,model, provider = get_client_and_model()


    print(f"\nUsing provider: {provider}")
    print(f"\nUsing model: {model}")

    response = client.responses.create(
        model=model,
        input=[
            {
                "role": "system",
                "content": [
                    {
                        "type": "input_text",
                        "text": "You are an expert proffesional email writer",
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
