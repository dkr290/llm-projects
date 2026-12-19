from jsonpatch import JsonPatchTestFailed
from langchain_core.prompts import HumanMessagePromptTemplate, AIMessagePromptTemplate, ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import StrOutputParser
from config.config import get_lmstudio_api_key,get_lmstudio_base_url,get_lmstudio_model
from langchain_core.output_parsers import JsonOutputParser
from pydantic import BaseModel,Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from typing import List, Optional


llm = ChatOpenAI(
   model=get_lmstudio_model(),
   api_key=get_lmstudio_api_key(),
   base_url=get_lmstudio_base_url(),
   reasoning_effort="none",
   temperature=0
)

def demo_str_parser():
    prompt = ChatPromptTemplate.from_template("Give me a one-word answer: What color is the sky?")
    parser = StrOutputParser()
    chain = prompt | llm | parser
    result = chain.invoke({})
    print(f"Result: '{result}' (type: {type(result).__name__})")

def demo_json_parser():
    "JSON Parser"
    prompt = ChatPromptTemplate.from_template(
          "Return a JSON object with keys 'city' and 'country' for: {place}\n"
          "Return ONLY valid JSON, no explanation."
      )
    parser = JsonOutputParser()
    chain = prompt | llm | parser
    result = chain.invoke({"place": "The Eiffel Tower"})
    print(result)
    print(f"City {result['city']}")


def demo_pydantic_pareser():
    class Recepie(BaseModel):
        name: str= Field(description="Name of the recepie")
        ingredients: List[str] = Field(description="List of ingredients")
        prep_time_minutes: int =     Field(description="Preparation time in minutes")
        difficulty: str = Field(description="easy,medium or hard")

    prompt = ChatPromptTemplate.from_template(
            "Create a simple recipe for: {dish}. "
            "Respond with ONLY the JSON object itself, do NOT wrap it in any extra keys.\n\n"
            "{format_instructions}"
        )

    parser = PydanticOutputParser(pydantic_object=Recepie)
    chain =prompt.partial(format_instructions=parser.get_format_instructions()) | llm | parser

    result: Recepie = chain.invoke({"dish": "pancakes"})
    print(f"Name:{result.name}")
    for ing in result.ingredients:
        print(f"-{ing}")

def demo_structured_output():
    class TaskExtraction(BaseModel):
        task: str = Field(description="The main task to do")
        priority: str = Field(description="high, medium, or low")
        deadline: Optional[str] = Field(description="Deadline if mentioned")
        assignee: Optional[str] = Field(description="Person assigned if mentioned")

    structured_model = llm.with_structured_output(TaskExtraction, method="json_schema")
    prompt = ChatPromptTemplate.from_template(
        "Extract task information from the message below.\n"
        "The JSON must always contain 'task' and 'priority'. "
        "Use null for 'deadline' and 'assignee' when they are not mentioned.\n\n"
        "Message: {text}"
    )
    chain = prompt | structured_model

    texts = [
             "John needs to finish the report by Friday - it's urgent",
             "We should update the docs sometime next week",
             "Critical: Fix the login bug ASAP",
         ]

    print("Task Extractions:")
    for text in texts:
        result= chain.invoke({"text": text})
        print(f"\nInput: {text}")
        print(f"  Task: {result.task}")
        print(f"  Priority: {result.priority}")
        print(f"  Deadline: {result.deadline}")
        print(f"  Assignee: {result.assignee}")



def demo_complex_schema():
    class Address(BaseModel):
        street: str = Field(description="Street address")
        city: str = Field(description="City name")
        state: Optional[str] = Field(description="State/province", default=None)
        zip_code: Optional[str] = Field(description="ZIP/postal code", default=None)


    class ContactInfo(BaseModel):
        email: Optional[str] = Field(description="Email address", default=None)
        phone: Optional[str] = Field(description="Phone number", default=None)

    class Company(BaseModel):
        name: str = Field(description="Company name")
        address: Address = Field(description="Company address")
        industry: str =  Field(description="Industry type")
        contact_info: ContactInfo = Field(description="Contact info")




    structured_model = llm.with_structured_output(Company, method="json_schema")
    prompt = ChatPromptTemplate.from_template(
           "Extract company information from the text below.\n"
           "Use null for any field that is not mentioned in the text.\n\n"
           "Text: {text}"
       )

    chain = prompt | structured_model
    result = chain.invoke(
            {
                "text": "Apple Inc. is a tech company with 160,000 employees based at "
                "One Apple Park Way, Cupertino, California 95014, USA. "
                "They make iPhones, MacBooks, and iPads. "
                "Reach them at contact@apple.com or call +1 (408) 996-1010."
            }
        )

    print(f"Company: {result.name}")
    print(f"Industry: {result.industry}")
    print(f"Address: {result.address.street}, {result.address.city}"
          + (f", {result.address.state}" if result.address.state else "")
          + (f" {result.address.zip_code}" if result.address.zip_code else ""))
    print(f"Email: {result.contact_info.email}")
    print(f"Phone: {result.contact_info.phone}")

def exercise_structured_extraction():
    """
    EXERCISE: Create a schema and chain that extracts:
    - Movie title
    - Year released
    - Director
    - Main actors (list)
    - Genre
    - Rating (1-10)

    Test with a movie description.
    """

    class Movie(BaseModel):
        title: str = Field(description="Movie title")
        year: str = Field(description="Year released")
        director: str = Field(description="Director name")
        actors: List[str] = Field(description="Maqin Actors")
        genre: str = Field(description="Genre")
        rating: int = Field(description="Rating from 1 to 10 ge=1 le=10")

    structured_model = llm.with_structured_output(Movie)
    prompt = ChatPromptTemplate.from_template(
        "Extract movie information from this review {review}")

    chain = prompt | structured_model

    result = chain.invoke(
        {
            "review": "The Dark Knight (2008) directed by Christopher Nolan is an "
            "absolute masterpiece. Christian Bale and Heath Ledger deliver "
            "incredible performances in this action thriller. 10/10!"
        }
    )
    print(f"Title: {result.title}")
    print(f"Year: {result.year}")
    print(f"Director: {result.director}")
    print(f"Actors: {result.actors}")
    print(f"Genre: {result.genre}")
    print(f"Rating: {result.rating}/10")


if __name__ == "__main__":
    print("=" * 50)
    print("Demo 1: String Parser")
    print("=" * 50)
    demo_str_parser()

    print("\n" + "=" * 50)
    print("Demo 2: JSON Parser")
    print("=" * 50)
    demo_json_parser()

    print("\n" + "=" * 50)
    print("Demo 3: Pydantic Parser")
    print("=" * 50)
    demo_pydantic_pareser()

    print("\n" + "=" * 50)
    print("Demo 4: Structured Output (Modern)")
    print("=" * 50)
    demo_structured_output()

    print("\n" + "=" * 50)
    print("Demo 5: Complex Schema")
    print("=" * 50)
    demo_complex_schema()

    print("\n" + "=" * 50)
    print("Exercise: Movie Extraction")
    print("=" * 50)
    exercise_structured_extraction()
