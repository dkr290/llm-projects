import httpx
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langsmith import traceable
from pydantic import BaseModel, Field

from .config.config import (
    get_openai_api_key,
    get_openai_model,
)


class QAResponse(BaseModel):
    """Structured response for the RAG question-answering system."""
    answer: str = Field(description="A clear, concise answer to the user's question. ")
    confidence: str = Field(description="How confident are you in this answer? 'High', 'Medium' or 'Low'", default= "Medium")
    reasoning: str = Field(description="The reasoning behind the answer provided")
    follow_up_questions: list[str] = Field(description="A list of follow up questions related to the topic.",default_factory=list)
    sources_needed: bool = Field(
        description="Indicates whether sources are needed for the answer",
        default=False

    )

class SmartBot:
    def __init__(
        self,
        model_name: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        temperature: float = 0.3,
    ):
        self.model = ChatOpenAI(
            api_key=api_key or get_openai_api_key(),      # picks up current env values
            model=model_name or get_openai_model(),
            temperature=temperature,
            http_client=httpx.Client(verify=False),
            http_async_client=httpx.AsyncClient(verify=False),
        ).with_structured_output(QAResponse)


        self.prompt = ChatPromptTemplate.from_messages(
            [
                           (
                               "system",
                               """You are a knowledgeable Q&A assistant.

           Your guidelines:
           - Answer questions accurately and concisely
           - Be honest about uncertainty - set confidence to 'low' if unsure
           - Provide clear reasoning for your answers
           - Suggest relevant follow-up questions
           - Indicate if external sources would help

           Always respond with accurate, helpful information.""",
                           ),
                           ("human", "{question}"),
                       ]
        )

        self.chain= self.prompt | self.model
    @traceable(name="ask_question",run_type="chain")
    def ask(self,question: str) -> QAResponse:
        try:
            resp = self.chain.invoke({"question":question})
            if not isinstance(resp, QAResponse):                # narrows type + runtime safety
                raise TypeError(f"Unexpected response type: {type(resp).__name__}")
            return resp                                         # underline gone

        except Exception as e:
            return QAResponse(
                answer="I'm sorry, I couldn't process your question at this time",
                confidence="low",
                reasoning=str(e),
                follow_up_questions=["Could you please try again later"],
                sources_needed=True
            )
    @traceable(name="ask_batch",run_type="chain")
    def ask_batch(self, questions: list[str]) -> list[QAResponse]:
        """Ask a batch of questions and return their responses."""
        inputs = [{"question": q} for q in questions]
        responses = self.chain.batch(inputs)
        result: list[QAResponse] = []
        for resp in responses:
            if not isinstance(resp, QAResponse):
                raise TypeError(f"Unexpected response type: {type(resp).__name__}")
            result.append(resp)
        return result
