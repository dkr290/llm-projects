#Build the prompt for the AI model
def build_email_prompt(
    email_type: str,
    tone: str,
    purpose: str,
    additional_context: str,
) -> str:


    return f"""
You are an expert professional email writer.

Generate a high-quality email using the following information.

Email Type:
{email_type}

Tone:
{tone}

Purpose:
{purpose}

Additional Context:
{additional_context}

Instructions:
1. Generate a strong subject line.
2. Write a professional email body.
3. Keep formatting clean and readable.
4. Match the requested tone.
5. Avoid robotic wording.
6. Make the email practical and realistic.

Return output using this structure:

Subject:
<subject line>

Email:
<email body>
"""
