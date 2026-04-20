from __future__ import annotations

from typing import Any, Literal, NotRequired, TypedDict


IntentLabel = Literal["daily_qa", "need_more_info", "knowledge_base", "file_qa", "image_qa"]


class RetrievalItem(TypedDict):
    source: str
    query: str
    content: Any


class PlannerTask(TypedDict):
    question: str
    source_type: Literal["structured", "unstructured"]
    search_mode: NotRequired[Literal["local", "global"]]


class AgentState(TypedDict, total=False):
    query: str
    rewritten_query: str
    intent: IntentLabel
    history: list[dict[str, str]]
    metadata: dict[str, Any]
    uploaded_file_path: str | None
    uploaded_image_path: str | None
    file_text: str
    image_description: str
    schema_text: str
    schema_payload: dict[str, Any]
    guardrail_passed: bool
    missing_information: list[str]
    planner_tasks: list[PlannerTask]
    structured_tasks: list[PlannerTask]
    unstructured_tasks: list[PlannerTask]
    expected_structured_results: int
    expected_unstructured_results: int
    subgraph_answer_ready: bool
    current_task: PlannerTask
    generated_cypher: str
    corrected_cypher: str
    structured_results: list[RetrievalItem]
    unstructured_results: list[RetrievalItem]
    retrieval_context: str
    answer: str
    final_answer: str
    hallucination_report: dict[str, Any]
    error: str | None
    retry_count: int
