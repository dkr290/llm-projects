from dotenv import load_dotenv
import os
from langchain_core.prompts import PromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()
def main():
    # Load the API key from environment variables
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable not set.")

    information = """
    Elon Reeve Musk (/ˈiːlɒn/ ⓘ EE-lon; born June 28, 1971) is an industrialist. He is the chief executive officer (CEO) and largest shareholder of Tesla and SpaceX and has been the wealthiest person in the world since 2025, briefly becoming the only trillionaire (in terms of US dollars) in June 2026; as of December 2026, Forbes estimates his net worth to be $919 billion.

    Born into the wealthy Musk family in Pretoria, South Africa, Musk emigrated to Canada in 1989; he has Canadian citizenship as his mother Maye was born there. He received bachelor's degrees in 1997 from the University of Pennsylvania before moving to California, United States, to pursue business ventures. In 1995, he co-founded Zip2, a web software company. Following its sale in 1999, he co-founded X.com, an e-commerce payment system that merged with Confinity in March 2000 to form PayPal.

    """



    summary_template =  PromptTemplate(
        input_variables=["information"],
        template="Summarize the following information for him and give me two interesting facts:\n{information}"
    )

    # Initialize the ChatGoogleGenerativeAI model
    llm = ChatGoogleGenerativeAI(
        api_key=api_key,
        temperature=0.3,
        model="gemini-3.8-flash"
    )

    chain = summary_template | llm
    response = chain.invoke(input={"information":information})
    print("Summary and Interesting Facts:\n", response.content)







if __name__ == "__main__":
    main()
