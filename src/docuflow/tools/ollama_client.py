import httpx
from langchain_ollama import ChatOllama

from docuflow.config.settings import settings

llm = ChatOllama(
    model=settings.model_name,
    base_url=settings.model_base_url,
    reasoning=False,
    num_predict=2048,
    temperature=0,
    client_kwargs={
        "timeout": httpx.Timeout(
            connect=settings.ollama_connect_timeout_seconds,
            read=settings.ollama_read_timeout_seconds,
            write=settings.ollama_read_timeout_seconds,
            pool=settings.ollama_connect_timeout_seconds,
        )
    },
)
