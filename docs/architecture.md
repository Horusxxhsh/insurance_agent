# 架构说明

## 主图

`rewrite_query` → `classify_intent` → 路由到以下分支：

- `daily_qa`
- `guardrail` → `need_more_info`
- `guardrail` → `knowledge_base`（子图）
- `extract_file_context` → `file_qa`
- `describe_image` → `image_qa`

所有分支最终进入 `hallucination_check`。

## 子图

`planner` 将问题拆为结构化与非结构化任务：

- 结构化：`generate_cypher` → `validate_cypher` → `repair_cypher`（最多3次）→ `execute_cypher`
- 非结构化：`unstructured_retrieval`

检索结果在 `reduce_parallel_results` 聚合后进入 `answer_from_context`。
