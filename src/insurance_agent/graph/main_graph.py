from __future__ import annotations

import logging
from langgraph.graph import END, START, StateGraph

from insurance_agent.graph.sub_graph import build_sub_graph
from insurance_agent.nodes.main_nodes import (
    answer_daily_question,
    answer_file_question,
    answer_image_question,
    append_history,
    ask_for_missing_information,
    classify_intent,
    describe_image,
    extract_file_context,
    hallucination_check,
    load_schema_guardrail,
    rewrite_query,
)
from insurance_agent.services.checkpoint import get_checkpointer
from insurance_agent.state import AgentState

logger = logging.getLogger(__name__)


def route_intent(state: AgentState) -> str:
    logger.info("route=main_graph.intent | intent=%s", state["intent"])
    return state["intent"]


def route_guardrail(state: AgentState) -> str:
    if not state.get("guardrail_passed"):
        logger.info("route=main_graph.guardrail | next=blocked")
        return "blocked"
    next_node = "need_more_info" if state["intent"] == "need_more_info" else "knowledge_base"
    logger.info("route=main_graph.guardrail | next=%s", next_node)
    return next_node


def build_main_graph():
    sub_graph = build_sub_graph()
    graph = StateGraph(AgentState)
    graph.add_node("rewrite_query", rewrite_query)
    graph.add_node("classify_intent", classify_intent)
    graph.add_node("daily_qa", answer_daily_question)
    graph.add_node("guardrail", load_schema_guardrail)
    graph.add_node("need_more_info", ask_for_missing_information)
    graph.add_node("knowledge_base", sub_graph)
    graph.add_node("extract_file_context", extract_file_context)
    graph.add_node("file_qa", answer_file_question)
    graph.add_node("describe_image", describe_image)
    graph.add_node("image_qa", answer_image_question)
    graph.add_node("hallucination_check", hallucination_check)
    graph.add_node("append_history", append_history)

    graph.add_edge(START, "rewrite_query")
    graph.add_edge("rewrite_query", "classify_intent")
    graph.add_conditional_edges(
        "classify_intent",
        route_intent,
        {
            "daily_qa": "daily_qa",
            "need_more_info": "guardrail",
            "knowledge_base": "guardrail",
            "file_qa": "extract_file_context",
            "image_qa": "describe_image",
        },
    )
    graph.add_conditional_edges(
        "guardrail",
        route_guardrail,
        {
            "blocked": "append_history",
            "need_more_info": "need_more_info",
            "knowledge_base": "knowledge_base",
        },
    )
    graph.add_edge("need_more_info", "append_history")
    graph.add_edge("daily_qa", "append_history")
    graph.add_edge("extract_file_context", "file_qa")
    graph.add_edge("file_qa", "append_history")
    graph.add_edge("describe_image", "image_qa")
    graph.add_edge("image_qa", "append_history")
    graph.add_edge("knowledge_base", "hallucination_check")
    graph.add_edge("hallucination_check", "append_history")
    graph.add_edge("append_history", END)
    return graph.compile(checkpointer=get_checkpointer())
