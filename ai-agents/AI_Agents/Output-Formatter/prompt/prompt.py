def of_build_prompt(user_text):
    """
    Builds structured extraction prompt.
    """


    message = f"""
    Extract structured information from the following text.

    Text:
    {user_text}

    Return ONLY valid JSON.

    Required JSON structure:

    {{
        "customer_name": "",
        "issue_type": "",
        "product": "",
        "priority": "",
        "summary": ""
    }}

    Rules:
    - Return valid JSON only
    - Do not include explanations
    - Do not include markdown
    - If value missing, use "unknown"
                    """
    return  message


def of_generate_response(user_text) -> str:
    """
    Generates AI response using selected prompt style.
    """



    # Build selected prompt.
    prompt = of_build_prompt(
       user_text=user_text,

    )
    return prompt
