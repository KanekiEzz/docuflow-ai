from langchine_ollama import ChatOllama
from docuflow.config.settings import settings

llm = ChatOllama(
    model=settings.model_name,
    base_url=settings.model_base_url
)
