from __future__ import annotations

from typing import Iterable

from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from insurance_agent.config import get_settings


class DeepSeekService:
    def __init__(self) -> None:
        settings = get_settings()
        embedding_api_key = settings.embedding_api_key or settings.deepseek_api_key
        embedding_base_url = settings.embedding_base_url or settings.deepseek_embedding_base_url
        embedding_model = settings.embedding_model or settings.deepseek_embedding_model
        self.chat_model = ChatOpenAI(
            model=settings.deepseek_chat_model,
            api_key=settings.deepseek_api_key,
            base_url=settings.deepseek_base_url,
            temperature=0,
        )
        self.reasoner_model = ChatOpenAI(
            model=settings.deepseek_reasoner_model,
            api_key=settings.deepseek_api_key,
            base_url=settings.deepseek_base_url,
            temperature=0,
        )
        self.embedding_model = OpenAIEmbeddings(
            model=embedding_model,
            api_key=embedding_api_key,
            base_url=embedding_base_url,
            check_embedding_ctx_length=False,
        )

    def invoke(self, prompt: str, *, reasoning: bool = False) -> str:
        model = self.reasoner_model if reasoning else self.chat_model
        return model.invoke(prompt).content

    def embed_query(self, text: str) -> list[float]:
        return self.embedding_model.embed_query(text)

    def embed_documents(self, texts: Iterable[str]) -> list[list[float]]:
        return self.embedding_model.embed_documents(list(texts))
