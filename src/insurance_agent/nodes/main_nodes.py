from __future__ import annotations

import logging
import math
from typing import Any

from insurance_agent.config import get_settings
from insurance_agent.prompts import (
    ANSWER_PROMPT,
    DAILY_QA_PROMPT,
    ENTITY_EXTRACTION_PROMPT,
    FILE_QA_PROMPT,
    GUARDRAIL_PROMPT,
    HALLUCINATION_JUDGE_PROMPT,
    IMAGE_QA_PROMPT,
    INTENT_PROMPT,
    MISSING_INFO_PROMPT,
    REWRITE_PROMPT,
)
from insurance_agent.services.container import (
    get_deepseek_service,
    get_doubao_service,
    get_neo4j_service,
)
from insurance_agent.state import AgentState
from insurance_agent.utils.file_loader import extract_file_text, image_to_base64
from insurance_agent.utils.json_utils import extract_json
from insurance_agent.utils.text_checks import jaccard_similarity, numeric_consistency

logger = logging.getLogger(__name__)


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def chunk_text(text: str, chunk_size: int = 2000) -> list[str]:
    normalized = (text or "").strip()
    if not normalized:
        return []
    return [normalized[index:index + chunk_size] for index in range(0, len(normalized), chunk_size)]


def should_apply_numeric_check(query: str) -> bool:
    normalized = (query or "").lower()
    descriptive_keywords = [
        "核心保障",
        "保障责任",
        "保障内容",
        "保障范围",
        "产品说明",
        "免责条款",
        "条款",
        "faq",
        "理赔流程",
        "介绍",
    ]
    if any(keyword in normalized for keyword in descriptive_keywords):
        return False

    numeric_keywords = [
        "保费",
        "余额",
        "金额",
        "多少钱",
        "几元",
        "几万",
        "赔付",
        "赔偿",
        "报销",
        "比例",
        "到期",
        "日期",
        "时间",
        "几号",
        "多久",
        "何时",
    ]
    return any(keyword in normalized for keyword in numeric_keywords)


def format_recent_history(history: list[dict[str, str]] | None, max_turns: int = 3) -> str:
    if not history:
        return ""
    recent_messages = history[-max_turns * 2 :]
    formatted: list[str] = []
    for item in recent_messages:
        role = item.get("role", "user")
        content = (item.get("content") or "").strip()
        if not content:
            continue
        speaker = "用户" if role == "user" else "助手"
        formatted.append(f"{speaker}: {content}")
    return "\n".join(formatted)


def normalize_entity(entity: str) -> str:
    normalized = (entity or "").strip().lower()
    for suffix in [
        "产品",
        "保险产品",
        "保障内容",
        "保障责任",
        "责任",
        "权益",
        "条款",
        "规则",
        "说明",
    ]:
        if normalized.endswith(suffix):
            normalized = normalized[: -len(suffix)].strip()
    return normalized


def entity_hit_rate(answer_entities: list[str], context_entities: list[str]) -> tuple[float, list[str], list[str]]:
    normalized_answer = [normalize_entity(entity) for entity in answer_entities if normalize_entity(entity)]
    normalized_context = [normalize_entity(entity) for entity in context_entities if normalize_entity(entity)]
    if not normalized_answer:
        return 1.0, [], []
    matched: list[str] = []
    missing: list[str] = []
    for answer_entity in normalized_answer:
        hit = any(
            answer_entity == context_entity
            or answer_entity in context_entity
            or context_entity in answer_entity
            for context_entity in normalized_context
        )
        if hit:
            matched.append(answer_entity)
        else:
            missing.append(answer_entity)
    return len(matched) / len(normalized_answer), matched, missing


def rewrite_query(state: AgentState) -> AgentState:
    logger.info("node=rewrite_query start | query=%s", state["query"])
    deepseek = get_deepseek_service()
    history_text = format_recent_history(state.get("history"))
    rewrite_query_text = state["query"]
    if history_text:
        rewrite_query_text = f"历史对话：\n{history_text}\n\n当前问题：{state['query']}"
    payload = extract_json(deepseek.invoke(REWRITE_PROMPT.format(query=rewrite_query_text)))
    state["rewritten_query"] = payload["rewritten_query"]
    logger.info("node=rewrite_query end | rewritten_query=%s", state["rewritten_query"])
    return state


def classify_intent(state: AgentState) -> AgentState:
    if state.get("uploaded_file_path"):
        state["intent"] = "file_qa"
        logger.info("node=classify_intent end | intent=file_qa | reason=uploaded_file")
        return state
    if state.get("uploaded_image_path"):
        state["intent"] = "image_qa"
        logger.info("node=classify_intent end | intent=image_qa | reason=uploaded_image")
        return state
    logger.info(
        "node=classify_intent start | original_query=%s | rewritten_query=%s",
        state["query"],
        state["rewritten_query"],
    )
    deepseek = get_deepseek_service()
    history_text = format_recent_history(state.get("history"))
    original_query = state["query"]
    rewritten_query = state["rewritten_query"]
    if history_text:
        original_query = f"历史对话：\n{history_text}\n\n当前问题：{state['query']}"
        rewritten_query = f"历史对话：\n{history_text}\n\n当前问题：{state['rewritten_query']}"
    payload = extract_json(
        deepseek.invoke(
            INTENT_PROMPT.format(
                original_query=original_query,
                rewritten_query=rewritten_query,
            )
        )
    )
    state["intent"] = payload["intent"]
    logger.info(
        "node=classify_intent end | intent=%s | reason=%s",
        state["intent"],
        payload.get("reason"),
    )
    return state


def load_schema_guardrail(state: AgentState) -> AgentState:
    logger.info("node=guardrail start | intent=%s | rewritten_query=%s", state.get("intent"), state["rewritten_query"])
    neo4j_service = get_neo4j_service()
    deepseek = get_deepseek_service()
    schema_text = neo4j_service.get_schema_text()
    payload = extract_json(
        deepseek.invoke(GUARDRAIL_PROMPT.format(query=state["rewritten_query"], schema=schema_text))
    )
    state["schema_text"] = schema_text
    state["schema_payload"] = neo4j_service.get_schema()
    state["guardrail_passed"] = bool(payload["can_answer"])
    if not state["guardrail_passed"]:
        state["answer"] = f"当前图谱范围内无法回答该问题：{payload.get('reason', '超出元数据能力边界')}"
        state["retrieval_context"] = state["answer"]
    logger.info(
        "node=guardrail end | guardrail_passed=%s | reason=%s",
        state["guardrail_passed"],
        payload.get("reason"),
    )
    return state


def ask_for_missing_information(state: AgentState) -> AgentState:
    logger.info("node=need_more_info start | rewritten_query=%s", state["rewritten_query"])
    deepseek = get_deepseek_service()
    payload = extract_json(
        deepseek.invoke(
            MISSING_INFO_PROMPT.format(query=state["rewritten_query"], schema=state["schema_text"])
        )
    )
    missing_information = payload.get("missing_information", [])
    follow_up = (payload.get("follow_up") or "").strip()
    if not follow_up:
        follow_up = f"需要补充：{', '.join(missing_information)}" if missing_information else "需要补充更多信息。"
    state["missing_information"] = missing_information
    state["answer"] = follow_up
    state["retrieval_context"] = follow_up
    logger.info(
        "node=need_more_info end | missing_information=%s",
        state["missing_information"],
    )
    return state


def answer_daily_question(state: AgentState) -> AgentState:
    logger.info("node=daily_qa start | rewritten_query=%s", state["rewritten_query"])
    deepseek = get_deepseek_service()
    history_text = format_recent_history(state.get("history"))
    query_text = state["query"]
    if history_text:
        query_text = f"历史对话：\n{history_text}\n\n当前问题：{state['query']}"
    state["answer"] = deepseek.invoke(
        DAILY_QA_PROMPT.format(query=query_text)
    )
    state["retrieval_context"] = state["answer"]
    logger.info("node=daily_qa end | answer_length=%s", len(state["answer"]))
    return state


def extract_file_context(state: AgentState) -> AgentState:
    logger.info("node=extract_file_context start | file_path=%s", state.get("uploaded_file_path"))
    state["file_text"] = extract_file_text(state["uploaded_file_path"])
    logger.info("node=extract_file_context end | file_text_length=%s", len(state["file_text"]))
    return state


def answer_file_question(state: AgentState) -> AgentState:
    logger.info("node=file_qa start | rewritten_query=%s", state["rewritten_query"])
    deepseek = get_deepseek_service()
    state["retrieval_context"] = state["file_text"]
    state["answer"] = deepseek.invoke(
        FILE_QA_PROMPT.format(query=state["rewritten_query"], context=state["file_text"])
    )
    logger.info("node=file_qa end | answer_length=%s", len(state["answer"]))
    return state


def describe_image(state: AgentState) -> AgentState:
    logger.info("node=describe_image start | image_path=%s", state.get("uploaded_image_path"))
    image_base64 = image_to_base64(state["uploaded_image_path"])
    state["image_description"] = get_doubao_service().describe_image(
        image_base64,
        state["rewritten_query"],
    )
    logger.info("node=describe_image end | description_length=%s", len(state["image_description"]))
    return state


def answer_image_question(state: AgentState) -> AgentState:
    logger.info("node=image_qa start | rewritten_query=%s", state["rewritten_query"])
    deepseek = get_deepseek_service()
    context = f"图片描述：{state['image_description']}"
    state["retrieval_context"] = context
    state["answer"] = deepseek.invoke(
        IMAGE_QA_PROMPT.format(query=state["rewritten_query"], context=context)
    )
    logger.info("node=image_qa end | answer_length=%s", len(state["answer"]))
    return state


def hallucination_check(state: AgentState) -> AgentState:
    logger.info(
        "node=hallucination_check start | intent=%s | has_context=%s",
        state.get("intent"),
        bool(state.get("retrieval_context") or state.get("file_text") or state.get("image_description")),
    )
    settings = get_settings()
    deepseek = get_deepseek_service()
    context = state.get("retrieval_context", "") or state.get("file_text", "") or state.get("image_description", "")
    if not context:
        context = state.get("answer", "通用回答场景，无外部检索上下文。")

    vector_error: str | None = None
    try:
        answer_vec = deepseek.embed_query(state["answer"])
        context_chunks = chunk_text(context, 2000)
        if not context_chunks:
            context_chunks = [context]
        chunk_scores: list[float] = []
        for chunk in context_chunks:
            chunk_vec = deepseek.embed_query(chunk)
            chunk_scores.append(cosine_similarity(answer_vec, chunk_vec))
        vector_score = max(chunk_scores) if chunk_scores else 0.0
        vector_passed = vector_score >= settings.similarity_threshold
    except Exception as exc:
        logger.exception("embedding based hallucination check failed")
        vector_error = str(exc)
        vector_score = 0.0
        vector_passed = True

    answer_entities = extract_json(deepseek.invoke(ENTITY_EXTRACTION_PROMPT.format(text=state["answer"])))["entities"]
    context_entities = extract_json(deepseek.invoke(ENTITY_EXTRACTION_PROMPT.format(text=context)))["entities"]
    entity_score, matched_entities, missing_entities = entity_hit_rate(answer_entities, context_entities)
    if should_apply_numeric_check(state["rewritten_query"]):
        numeric_report = numeric_consistency(state["rewritten_query"], context, state["answer"])
    else:
        numeric_report = {
            "passed": True,
            "query_numbers": [],
            "context_numbers": [],
            "answer_numbers": [],
            "unsupported_numbers": [],
            "query_context_gap": [],
            "mode": "skipped",
        }

    checks: dict[str, Any] = {
        "vector_similarity": {
            "score": vector_score,
            "threshold": settings.similarity_threshold,
            "passed": vector_passed,
            "error": vector_error,
        },
        "entity_similarity": {
            "score": entity_score,
            "threshold": settings.entity_similarity_threshold,
            "passed": entity_score >= settings.entity_similarity_threshold,
            "matched_entities": matched_entities,
            "missing_entities": missing_entities,
        },
        "numeric_consistency": numeric_report,
    }
    judge_payload = extract_json(
        deepseek.invoke(
            HALLUCINATION_JUDGE_PROMPT.format(
                query=state["rewritten_query"],
                context=context,
                answer=state["answer"],
                checks=checks,
            )
        )
    )
    passed = (
        checks["vector_similarity"]["passed"]
        and checks["entity_similarity"]["passed"]
        and numeric_report["passed"]
        and judge_payload["passed"]
    )
    state["hallucination_report"] = {"checks": checks, "judge": judge_payload}
    state["final_answer"] = state["answer"] if passed else "回答暂不可用，请补充信息或重新提问。"
    logger.info(
        "node=hallucination_check entity_details | score=%s | matched=%s | missing=%s",
        entity_score,
        matched_entities,
        missing_entities,
    )
    logger.info(
        "node=hallucination_check end | passed=%s | vector_passed=%s | entity_passed=%s | numeric_passed=%s",
        passed,
        checks["vector_similarity"]["passed"],
        checks["entity_similarity"]["passed"],
        numeric_report["passed"],
    )
    return state


def append_history(state: AgentState) -> AgentState:
    current_history = list(state.get("history", []))
    user_message = (state.get("query") or "").strip()
    assistant_message = (state.get("final_answer") or state.get("answer") or "").strip()
    if user_message:
        current_history.append({"role": "user", "content": user_message})
    if assistant_message:
        current_history.append({"role": "assistant", "content": assistant_message})
    trimmed_history = current_history[-10:]
    logger.info("node=append_history end | history_length=%s", len(trimmed_history))
    return {"history": trimmed_history}
