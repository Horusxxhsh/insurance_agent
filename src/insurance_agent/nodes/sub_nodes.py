from __future__ import annotations

import logging
from langgraph.constants import Send

from insurance_agent.prompts import (
    ANSWER_PROMPT,
    CYPHER_GENERATION_PROMPT,
    CYPHER_REPAIR_PROMPT,
    PLANNER_PROMPT,
)
from insurance_agent.services.container import (
    get_deepseek_service,
    get_graphrag_service,
    get_neo4j_service,
)
from insurance_agent.state import AgentState, PlannerTask
from insurance_agent.utils.json_utils import extract_json

logger = logging.getLogger(__name__)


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


def planner_node(state: AgentState) -> AgentState:
    logger.info("node=subgraph.planner start | rewritten_query=%s", state["rewritten_query"])
    deepseek = get_deepseek_service()
    history_text = format_recent_history(state.get("history"))
    planner_query = state["rewritten_query"]
    if history_text:
        planner_query = f"历史对话：\n{history_text}\n\n当前问题：{state['rewritten_query']}"
    payload = extract_json(deepseek.invoke(PLANNER_PROMPT.format(query=planner_query)))
    tasks = payload["tasks"]
    state["planner_tasks"] = tasks
    state["structured_tasks"] = [task for task in tasks if task["source_type"] == "structured"]
    state["unstructured_tasks"] = [task for task in tasks if task["source_type"] == "unstructured"]
    state["expected_structured_results"] = min(len(state["structured_tasks"]), 1)
    state["expected_unstructured_results"] = len(state["unstructured_tasks"])
    state["subgraph_answer_ready"] = False
    state["structured_results"] = []
    state["unstructured_results"] = []
    logger.info(
        "node=subgraph.planner end | structured_tasks=%s | unstructured_tasks=%s",
        len(state["structured_tasks"]),
        len(state["unstructured_tasks"]),
    )
    return state


def dispatch_structured_tasks(state: AgentState) -> list[Send]:
    tasks = state.get("structured_tasks", [])
    logger.info("route=subgraph.dispatch_structured | count=%s", len(tasks))
    if not tasks:
        return []
    if len(tasks) > 1:
        logger.warning("route=subgraph.dispatch_structured | multiple structured tasks detected, using first task only")
    task = tasks[0]
    return [
        Send(
            "generate_cypher",
            {**state, "current_task": task, "retry_count": 0, "error": None},
        )
    ]


def dispatch_unstructured_tasks(state: AgentState) -> list[Send]:
    logger.info("route=subgraph.dispatch_unstructured | count=%s", len(state.get("unstructured_tasks", [])))
    return [
        Send("unstructured_retrieval", {**state, "current_task": task})
        for task in state.get("unstructured_tasks", [])
    ]


def generate_cypher(state: AgentState) -> AgentState:
    logger.info("node=generate_cypher start | task=%s", state["current_task"]["question"])
    deepseek = get_deepseek_service()
    task: PlannerTask = state["current_task"]
    payload = extract_json(
        deepseek.invoke(
            CYPHER_GENERATION_PROMPT.format(query=task["question"], schema=state["schema_text"])
        )
    )
    generated_cypher = payload["cypher"]
    logger.info("node=generate_cypher end | cypher=%s", generated_cypher)
    return {
        "current_task": task,
        "schema_text": state["schema_text"],
        "metadata": state.get("metadata", {}),
        "generated_cypher": generated_cypher,
        "retry_count": state.get("retry_count", 0),
        "error": None,
    }


def validate_cypher(state: AgentState) -> AgentState:
    logger.info("node=validate_cypher start | task=%s", state["current_task"]["question"])
    neo4j_service = get_neo4j_service()
    cypher = state["generated_cypher"]
    errors: list[str] = []
    try:
        neo4j_service.explain(cypher)
    except Exception as exc:
        errors.append(f"EXPLAIN校验失败: {exc}")
    corrected = neo4j_service.correct_cypher(cypher)
    if corrected != cypher:
        errors.append(f"关系方向可能错误，建议修正为: {corrected}")
    if not neo4j_service.is_read_only(cypher):
        errors.append("Cypher包含写库或危险操作，只允许只读查询")
    error = "; ".join(errors) if errors else None
    logger.info(
        "node=validate_cypher end | has_error=%s | error=%s",
        bool(error),
        error,
    )
    return {
        "current_task": state["current_task"],
        "schema_text": state["schema_text"],
        "metadata": state.get("metadata", {}),
        "generated_cypher": state["generated_cypher"],
        "corrected_cypher": corrected,
        "retry_count": state.get("retry_count", 0),
        "error": error,
    }


def should_repair_cypher(state: AgentState) -> str:
    if not state.get("error"):
        logger.info("route=validate_cypher -> execute_cypher")
        return "execute_cypher"
    if state.get("retry_count", 0) >= 3:
        logger.info("route=validate_cypher -> structured_failed | retry_count=%s", state.get("retry_count", 0))
        return "structured_failed"
    logger.info("route=validate_cypher -> repair_cypher | retry_count=%s", state.get("retry_count", 0))
    return "repair_cypher"


def repair_cypher(state: AgentState) -> AgentState:
    logger.info(
        "node=repair_cypher start | task=%s | retry_count=%s | error=%s",
        state["current_task"]["question"],
        state.get("retry_count", 0),
        state.get("error"),
    )
    deepseek = get_deepseek_service()
    task: PlannerTask = state["current_task"]
    payload = extract_json(
        deepseek.invoke(
            CYPHER_REPAIR_PROMPT.format(
                query=task["question"],
                schema=state["schema_text"],
                cypher=state["generated_cypher"],
                error=state["error"],
            )
        )
    )
    generated_cypher = payload["cypher"]
    retry_count = state.get("retry_count", 0) + 1
    logger.info("node=repair_cypher end | retry_count=%s | cypher=%s", retry_count, generated_cypher)
    return {
        "current_task": task,
        "schema_text": state["schema_text"],
        "metadata": state.get("metadata", {}),
        "generated_cypher": generated_cypher,
        "retry_count": retry_count,
        "error": None,
    }


def execute_cypher(state: AgentState) -> AgentState:
    logger.info("node=execute_cypher start | task=%s", state["current_task"]["question"])
    task: PlannerTask = state["current_task"]
    cypher = state.get("corrected_cypher") or state["generated_cypher"]
    rows = get_neo4j_service().run_query(cypher, state.get("metadata", {}))
    logger.info("node=execute_cypher end | rows=%s", len(rows))
    return {"structured_results": [{"source": "neo4j", "query": task["question"], "content": rows}]}


def structured_failed(state: AgentState) -> AgentState:
    logger.warning(
        "node=structured_failed | task=%s | error=%s",
        state["current_task"]["question"],
        state.get("error"),
    )
    task: PlannerTask = state["current_task"]
    return {
        "structured_results": [
            {"source": "neo4j", "query": task["question"], "content": f"结构化检索失败：{state.get('error', '超过最大修复次数')}"}
        ]
    }


def retrieve_graphrag(state: AgentState) -> AgentState:
    logger.info(
        "node=retrieve_graphrag start | task=%s | mode=%s",
        state["current_task"]["question"],
        state["current_task"].get("search_mode", "local"),
    )
    graphrag = get_graphrag_service()
    task: PlannerTask = state["current_task"]
    mode = task.get("search_mode", "local")
    result = graphrag.global_search(task["question"]) if mode == "global" else graphrag.local_search(task["question"])
    logger.info("node=retrieve_graphrag end | mode=%s", mode)
    return {
        "unstructured_results": [
            {"source": f"graphrag:{mode}", "query": task["question"], "content": result}
        ]
    }


def wait_for_parallel_results(state: AgentState) -> AgentState:
    structured_count = len(state.get("structured_results", []))
    unstructured_count = len(state.get("unstructured_results", []))
    expected_structured = state.get("expected_structured_results", 0)
    expected_unstructured = state.get("expected_unstructured_results", 0)
    ready = (
        structured_count >= expected_structured
        and unstructured_count >= expected_unstructured
    )
    logger.info(
        "node=wait_for_parallel_results | structured=%s/%s | unstructured=%s/%s | ready=%s",
        structured_count,
        expected_structured,
        unstructured_count,
        expected_unstructured,
        ready,
    )
    return {"subgraph_answer_ready": ready}


def route_parallel_join(state: AgentState) -> str:
    if state.get("subgraph_answer_ready"):
        logger.info("route=subgraph.join | next=reduce_parallel_results")
        return "reduce_parallel_results"
    logger.info("route=subgraph.join | next=wait")
    return "wait"


def reduce_parallel_results(state: AgentState) -> AgentState:
    logger.info(
        "node=reduce_parallel_results start | structured=%s | unstructured=%s",
        len(state.get("structured_results", [])),
        len(state.get("unstructured_results", [])),
    )
    context_chunks: list[str] = []
    for item in state.get("structured_results", []) + state.get("unstructured_results", []):
        context_chunks.append(f"[{item['source']}] {item['query']}\n{item['content']}")
    retrieval_context = "\n\n".join(context_chunks)
    logger.info("node=reduce_parallel_results end | context_length=%s", len(retrieval_context))
    return {"retrieval_context": retrieval_context}


def answer_from_context(state: AgentState) -> AgentState:
    logger.info("node=answer_from_context start | rewritten_query=%s", state["rewritten_query"])
    deepseek = get_deepseek_service()
    history_text = format_recent_history(state.get("history"), max_turns=2)
    answer_query = state["rewritten_query"]
    if history_text:
        answer_query = f"历史对话：\n{history_text}\n\n当前问题：{state['rewritten_query']}"
    answer = deepseek.invoke(
        ANSWER_PROMPT.format(query=answer_query, context=state["retrieval_context"])
    )
    logger.info("node=answer_from_context end | answer_length=%s", len(answer))
    return {"answer": answer}
