# Repository Guidelines

## 项目结构与模块组织
本项目用于构建保险客服 Agent，核心采用 `LangChain` + `LangGraph` 的状态路由架构，建议按职责拆分：

- `src/graph/main_graph/`：主图，负责问题改写、意图识别与总路由
- `src/graph/sub_graph/`：子图，负责知识库检索、结果融合与回答生成
- `src/nodes/`：通用节点，如安全护栏、Cypher 生成、幻觉检测、文件解析、图片解析
- `src/prompts/`：各节点提示词，按 `rewrite/intent/cypher/hallucination` 分类
- `src/services/`：模型、Neo4j、GraphRAG、向量检索等外部服务封装
- `tests/`：与源码目录镜像，重点覆盖路由、校验、循环修复与并发分发
- `docs/`：架构图、状态流、数据字典与接口说明

## 架构约定
主图先执行用户问题改写，再进行五分类意图识别：

1. 日常问答：直接调用 `DeepSeek` 文本模型回答  
2. 信息不充分：先过 `Neo4j getSchema` 安全护栏，再由 `DeepSeek` 判断缺失槽位；若图谱元数据不支持该问题，直接拒答或说明能力边界  
3. 知识库问答：同样先经过安全护栏，再进入子图；`planner` 将问题拆为结构化检索与非结构化检索，可通过 `LangGraph Send API` 并发执行  
4. 文件问答：提取上传文件文本后作为上下文回答  
5. 图片问答：图片转 `base64` 后调用豆包 `Seed 1.6` 生成描述，再交给 `DeepSeek` 回答  

除多模态图片描述外，所有模型统一使用 `DeepSeek`。子图中的结构化链路必须包含：带 `few-shot` 提示的 Cypher 生成、`EXPLAIN` 校验、`correctCypher` 校验、`SET/DELETE` 等危险语句拦截、错误归一到 `error` 字段、最多 3 次修复循环。通过校验后执行查询，并与非结构化结果合并后交给回答节点。非结构化链路统一走 `GraphRAG`，支持 `local search` 与 `global search`。

## 子图与校验约定
- `planner` 可把一个问题拆成多个子问题，例如“余额够不够支付下月保费”拆为“账户余额”和“下月保费”
- 结构化与非结构化检索结果需要统一聚合为 `context`，再由回答节点生成最终答复
- 幻觉检测必须串行覆盖四步：问题与检索内容的向量相似度、回答实体与检索实体相似度、数值正则校验、模型最终判定
- 只有通过幻觉检测的答案才能返回前端；否则返回兜底说明或人工处理提示

## 构建、测试与开发命令
建议提供统一命令入口，并保持文档同步：

- `python -m venv .venv`：创建虚拟环境
- `pip install -r requirements.txt`：安装依赖
- `pytest`：运行全部测试
- `pytest tests/graph/test_main_router.py`：运行单模块测试
- `uvicorn app.main:app --reload`：本地启动接口服务

## 代码风格与命名规范
- Python 使用 4 空格缩进，遵循类型标注
- 文件名使用 `snake_case`，类名使用 `PascalCase`
- 节点函数建议使用动词命名，如 `rewrite_query`、`validate_cypher`
- LangGraph 状态字段保持稳定命名，如 `query`、`rewritten_query`、`intent`、`sub_queries`、`context`、`error`
- 提示词、图编排、外部服务调用分层，避免在单个节点中混写

## 测试规范
重点测试主图路由、子图并发、Cypher 修复循环、权限拦截、`GraphRAG local/global` 分支、幻觉检测和文件/图片链路。测试命名建议使用 `test_<module>.py`。涉及 Neo4j、GraphRAG、DeepSeek、豆包的能力，优先通过 mock 隔离外部依赖。

## 提交与合并请求规范
建议使用 Conventional Commits，例如 `feat: add subgraph planner`、`fix: block delete cypher`。PR 需说明变更目的、状态流影响、测试结果；若调整提示词、路由规则或图结构，请同步更新 `docs/`。

## 安全与配置建议
严禁执行写库语句，所有 Cypher 默认只读。密钥统一放入 `.env`，例如 `DEEPSEEK_API_KEY`、`DOUBAO_API_KEY`、`NEO4J_URI`、`NEO4J_USERNAME`、`NEO4J_PASSWORD`。不要提交客户隐私、业务数据或真实凭据。
