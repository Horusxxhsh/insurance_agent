from __future__ import annotations

import logging
import re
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

PERSONAL_QUERY_KEYWORDS = [
    "我的",
    "本人",
    "保单",
    "账户",
    "理赔",
    "保费",
    "余额",
    "到期",
    "续保",
    "状态",
]

POLICY_ID_PATTERN = re.compile(r"\bPOL\d+\b", re.IGNORECASE)
ACCOUNT_ID_PATTERN = re.compile(r"\bACC\d+\b", re.IGNORECASE)
CLAIM_ID_PATTERN = re.compile(r"\bCLM\d+\b", re.IGNORECASE)
PARAMETER_PATTERN = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)")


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


def is_personal_structured_query(text: str) -> bool:
    normalized = (text or "").strip()
    return any(keyword in normalized for keyword in PERSONAL_QUERY_KEYWORDS)


def extract_first_identifier(pattern: re.Pattern[str], *texts: str) -> str | None:
    for text in texts:
        normalized = (text or "").strip()
        if not normalized:
            continue
        match = pattern.search(normalized)
        if match:
            return match.group(0).upper()
    return None


def extract_cypher_parameters(cypher: str) -> set[str]:
    return set(PARAMETER_PATTERN.findall(cypher or ""))


def build_validation_parameters(cypher: str, metadata: dict | None) -> dict:
    parameters = dict(metadata or {})
    for name in extract_cypher_parameters(cypher):
        parameters.setdefault(name, "__VALIDATION_PLACEHOLDER__")
    return parameters


def build_missing_parameter_result(task: PlannerTask, missing_parameters: list[str]) -> AgentState:
    field_labels = {
        "policy_id": "保单号",
        "account_id": "账户号",
        "claim_id": "理赔单号",
        "customer_id": "客户身份信息",
    }
    labels = [field_labels.get(name, name) for name in missing_parameters]
    message = f"还需要补充：{', '.join(labels)}。"
    logger.warning(
        "node=execute_cypher blocked | task=%s | reason=missing_parameters | missing=%s",
        task["question"],
        missing_parameters,
    )
    return {
        "structured_results": [
            {"source": "neo4j", "query": task["question"], "content": message}
        ]
    }


def enrich_metadata_for_cypher(task: PlannerTask, cypher: str, metadata: dict | None) -> dict:
    enriched = dict(metadata or {})
    customer_id = enriched.get("customer_id")
    if not customer_id:
        return enriched

    parameters = extract_cypher_parameters(cypher)
    if "policy_id" in parameters and not enriched.get("policy_id"):
        policy_ids = get_neo4j_service().get_customer_policy_ids(customer_id)
        if len(policy_ids) == 1:
            enriched["policy_id"] = policy_ids[0]
            logger.info(
                "node=execute_cypher metadata_enriched | task=%s | field=policy_id | value=%s | reason=single_policy_customer",
                task["question"],
                policy_ids[0],
            )
    return enriched


def build_personal_query_guard_result(task: PlannerTask, message: str) -> AgentState:
    logger.warning("node=execute_cypher blocked | task=%s | reason=%s", task["question"], message)
    return {
        "structured_results": [
            {"source": "neo4j", "query": task["question"], "content": message}
        ]
    }


def validate_personal_query_access(task: PlannerTask, cypher: str, metadata: dict) -> str | None:
    question = task.get("question", "")
    if not is_personal_structured_query(question):
        return None

    customer_id = (metadata or {}).get("customer_id")
    if not customer_id:
        return "未识别到当前用户身份，无法查询个人保单、账户或理赔信息。请先完成身份绑定或提供客户身份信息。"

    policy_id = extract_first_identifier(POLICY_ID_PATTERN, question, cypher, str(metadata.get("policy_id", "")))
    if policy_id:
        rows = get_neo4j_service().run_query(
            """
            MATCH (c:Customer {customer_id: $customer_id})-[:OWNS]->(p:Policy {policy_id: $policy_id})
            RETURN p.policy_id AS policy_id
            """,
            {"customer_id": customer_id, "policy_id": policy_id},
        )
        if not rows:
            return f"未查询到保单号 {policy_id} 对应的个人保单信息，或该保单不属于当前用户。"

    account_id = extract_first_identifier(ACCOUNT_ID_PATTERN, question, cypher)
    if account_id:
        rows = get_neo4j_service().run_query(
            """
            MATCH (c:Customer {customer_id: $customer_id})-[:HAS_ACCOUNT]->(a:Account {account_id: $account_id})
            RETURN a.account_id AS account_id
            """,
            {"customer_id": customer_id, "account_id": account_id},
        )
        if not rows:
            return f"未查询到账户号 {account_id} 对应的个人账户信息，或该账户不属于当前用户。"

    claim_id = extract_first_identifier(CLAIM_ID_PATTERN, question, cypher)
    if claim_id:
        rows = get_neo4j_service().run_query(
            """
            MATCH (c:Customer {customer_id: $customer_id})-[:FILED]->(cl:Claim {claim_id: $claim_id})
            RETURN cl.claim_id AS claim_id
            """,
            {"customer_id": customer_id, "claim_id": claim_id},
        )
        if not rows:
            return f"未查询到理赔单号 {claim_id} 对应的个人理赔信息，或该理赔单不属于当前用户。"

    return None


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
        neo4j_service.explain(cypher, build_validation_parameters(cypher, state.get("metadata", {})))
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
    metadata = enrich_metadata_for_cypher(task, cypher, state.get("metadata", {}))
    missing_parameters = sorted(
        name for name in extract_cypher_parameters(cypher) if metadata.get(name) in (None, "")
    )
    if missing_parameters:
        return build_missing_parameter_result(task, missing_parameters)
    access_error = validate_personal_query_access(task, cypher, metadata)
    if access_error:
        return build_personal_query_guard_result(task, access_error)
    rows = get_neo4j_service().run_query(cypher, metadata)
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
