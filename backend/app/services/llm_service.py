from typing import List

from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from app.config import settings


def get_embeddings_client() -> OpenAIEmbeddings:
    """
    Returns a configured LangChain OpenAIEmbeddings client.
    """
    return OpenAIEmbeddings(
        model="text-embedding-3-small",
        openai_api_key=settings.OPENAI_API_KEY,
    )


def get_llm_client(temperature: float = 0.0) -> ChatOpenAI:
    """
    Returns a configured LangChain ChatOpenAI client.
    """
    return ChatOpenAI(
        model=settings.OPENAI_MODEL,
        temperature=temperature,
        openai_api_key=settings.OPENAI_API_KEY,
    )


async def get_text_embedding(text: str) -> List[float]:
    """
    Generates a 1536-dimensional vector embedding for a given text.
    """
    embeddings = get_embeddings_client()
    return await embeddings.aembed_query(text)
