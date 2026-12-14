def build_prompt(topic,prompt_style):
    """
    Build different prompt styles.
    This demonstrates how prompts
    significately affect AI outputs.
    """

    if prompt_style == "Simple":
        message = f"""
        Explain:
        {topic}
                    """
        return  message

    elif prompt_style == "Beginner Friendly":
        message = f"""
    Explain the following topic in very simple language.
    Topic:
        {topic}
    Requirements:
        - Use beginner friendly language
        - Use examples
        - Avoid complex jargon
        - Explain step-by-step
                  """
        return message

    elif prompt_style == "Expert Level":
        message = f"""
    Explain the following topic from an expert engineering perspective.

    Topic:
        {topic}
    Requirements:
        - Include Architecture insights
        - Include production considerations
        - Include tradeoffs
        - Include real-world examples
        - Include scalability concerns
                  """
        return message

    elif prompt_style == "Step-by-Step":
        message = f"""
    Explain the following topic step-by-step.

    Topic:
    {topic}

    Requirements:
    1. Start with basics
    2. Gradually increase complexity
    3. Use practical examples
    4. Explain WHY things work
    5. Add real-world analogy
    """
        return message

def generate_response(topic, prompt_style) -> str:
    """
    Generates AI response using selected prompt style.
    """

    # Validate input.
    if not topic.strip():
        return "Please enter a topic."

    # Build selected prompt.
    prompt = build_prompt(
        topic=topic,
        prompt_style=prompt_style,
    )
    return prompt
