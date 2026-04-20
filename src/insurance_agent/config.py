from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = Field(default="dev", alias="APP_ENV")
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")

    deepseek_api_key: str = Field(alias="DEEPSEEK_API_KEY")
    deepseek_base_url: str = Field(default="https://api.deepseek.com", alias="DEEPSEEK_BASE_URL")
    deepseek_chat_model: str = Field(default="deepseek-chat", alias="DEEPSEEK_CHAT_MODEL")
    deepseek_reasoner_model: str = Field(default="deepseek-reasoner", alias="DEEPSEEK_REASONER_MODEL")
    deepseek_embedding_base_url: str = Field(default="https://api.deepseek.com", alias="DEEPSEEK_EMBEDDING_BASE_URL")
    deepseek_embedding_model: str = Field(default="deepseek-embedding", alias="DEEPSEEK_EMBEDDING_MODEL")
    embedding_api_key: str | None = Field(default=None, alias="EMBEDDING_API_KEY")
    embedding_base_url: str | None = Field(default=None, alias="EMBEDDING_BASE_URL")
    embedding_model: str | None = Field(default=None, alias="EMBEDDING_MODEL")

    doubao_api_key: str = Field(alias="DOUBAO_API_KEY")
    doubao_base_url: str = Field(alias="DOUBAO_BASE_URL")
    doubao_vision_model: str = Field(alias="DOUBAO_VISION_MODEL")

    intent_model_url: str | None = Field(default=None, alias="INTENT_MODEL_URL")
    intent_model_name: str = Field(default="default", alias="INTENT_MODEL_NAME")
    intent_model_api_key: str | None = Field(default=None, alias="INTENT_MODEL_API_KEY")
    intent_model_timeout: int = Field(default=120, alias="INTENT_MODEL_TIMEOUT")

    neo4j_uri: str = Field(alias="NEO4J_URI")
    neo4j_username: str = Field(alias="NEO4J_USERNAME")
    neo4j_password: str = Field(alias="NEO4J_PASSWORD")
    neo4j_database: str = Field(default="neo4j", alias="NEO4J_DATABASE")

    graphrag_root: str = Field(alias="GRAPHRAG_ROOT")
    graphrag_community_level: int = Field(default=2, alias="GRAPHRAG_COMMUNITY_LEVEL")
    similarity_threshold: float = Field(default=0.45, alias="SIMILARITY_THRESHOLD")
    entity_similarity_threshold: float = Field(default=0.5, alias="ENTITY_SIMILARITY_THRESHOLD")
    checkpoint_namespace: str = Field(default="insurance-agent", alias="CHECKPOINT_NAMESPACE")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_dir: str = Field(default="./logs", alias="LOG_DIR")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
