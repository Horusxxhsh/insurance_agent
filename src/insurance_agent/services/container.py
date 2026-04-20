from functools import lru_cache

from insurance_agent.services.deepseek import DeepSeekService
from insurance_agent.services.doubao_vision import DoubaoVisionService
from insurance_agent.services.graphrag_service import GraphRAGService
from insurance_agent.services.intent_classifier import IntentClassifierService
from insurance_agent.services.neo4j_service import Neo4jService


@lru_cache(maxsize=1)
def get_deepseek_service() -> DeepSeekService:
    return DeepSeekService()


@lru_cache(maxsize=1)
def get_doubao_service() -> DoubaoVisionService:
    return DoubaoVisionService()


@lru_cache(maxsize=1)
def get_intent_classifier_service() -> IntentClassifierService:
    return IntentClassifierService()


@lru_cache(maxsize=1)
def get_neo4j_service() -> Neo4jService:
    return Neo4jService()


@lru_cache(maxsize=1)
def get_graphrag_service() -> GraphRAGService:
    return GraphRAGService()
