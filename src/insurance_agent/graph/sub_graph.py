from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from insurance_agent.nodes.sub_nodes import (
    answer_from_context,
    dispatch_structured_tasks,
    dispatch_unstructured_tasks,
    execute_cypher,
    generate_cypher,
    planner_node,
    reduce_parallel_results,
    repair_cypher,
    retrieve_graphrag,
    route_parallel_join,
    should_repair_cypher,
    structured_failed,
    validate_cypher,
    wait_for_parallel_results,
)


class SubGraphState(TypedDict, total=False):
    query: str
    rewritten_query: str
    schema_text: str
    metadata: dict
    planner_tasks: list[dict]
    structured_tasks: list[dict]
    unstructured_tasks: list[dict]
    current_task: dict
    generated_cypher: str
    corrected_cypher: str
    error: str | None
    retry_count: int
    structured_results: list[dict]
    unstructured_results: list[dict]
    expected_structured_results: int
    expected_unstructured_results: int
    subgraph_answer_ready: bool
    retrieval_context: str
    answer: str


def build_sub_graph():
    graph = StateGraph(SubGraphState)
    graph.add_node("planner", planner_node)
    graph.add_node("generate_cypher", generate_cypher)
    graph.add_node("validate_cypher", validate_cypher)
    graph.add_node("repair_cypher", repair_cypher)
    graph.add_node("execute_cypher", execute_cypher)
    graph.add_node("structured_failed", structured_failed)
    graph.add_node("unstructured_retrieval", retrieve_graphrag)
    graph.add_node("wait_for_parallel_results", wait_for_parallel_results)
    graph.add_node("reduce_parallel_results", reduce_parallel_results)
    graph.add_node("answer_from_context", answer_from_context)

    graph.add_edge(START, "planner")
    graph.add_conditional_edges("planner", dispatch_structured_tasks, ["generate_cypher"])
    graph.add_conditional_edges("planner", dispatch_unstructured_tasks, ["unstructured_retrieval"])
    graph.add_edge("generate_cypher", "validate_cypher")
    graph.add_conditional_edges(
        "validate_cypher",
        should_repair_cypher,
        {
            "repair_cypher": "repair_cypher",
            "execute_cypher": "execute_cypher",
            "structured_failed": "structured_failed",
        },
    )
    graph.add_edge("repair_cypher", "validate_cypher")
    graph.add_edge("execute_cypher", "wait_for_parallel_results")
    graph.add_edge("structured_failed", "wait_for_parallel_results")
    graph.add_edge("unstructured_retrieval", "wait_for_parallel_results")
    graph.add_conditional_edges(
        "wait_for_parallel_results",
        route_parallel_join,
        {
            "wait": END,
            "reduce_parallel_results": "reduce_parallel_results",
        },
    )
    graph.add_edge("reduce_parallel_results", "answer_from_context")
    graph.add_edge("answer_from_context", END)
    return graph.compile()
