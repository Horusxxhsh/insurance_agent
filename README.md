# 保险客服 Agent

基于 `LangChain` + `LangGraph` 的保险客服 Agent，采用“主图 + 子图”的状态路由架构：

- 主图：问题改写、意图识别、主路由、安全护栏、缺信息追问、文件/图片问答
- 子图：结构化检索、非结构化检索、上下文聚合、回答生成、幻觉检测

## 主要能力

- 日常问答：寒暄、感谢、基础闲聊
- 个人信息查询：保单、保费、账户、理赔、到期日等
- 产品知识问答：保障责任、免责条款、FAQ、理赔流程
- 文件问答：上传文件后提取文本并回答
- 图片问答：图片转描述后再进入文本问答链路

## 技术栈

- `FastAPI`
- `LangChain`
- `LangGraph`
- `Neo4j`
- `GraphRAG`
- `DeepSeek`
- 豆包视觉模型

## 安装

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

将 `.env.example` 复制为 `.env` 后填写必要配置。

## 关键配置

基础配置：

- `DEEPSEEK_API_KEY`
- `DOUBAO_API_KEY`
- `DOUBAO_BASE_URL`
- `DOUBAO_VISION_MODEL`
- `NEO4J_URI`
- `NEO4J_USERNAME`
- `NEO4J_PASSWORD`
- `GRAPHRAG_ROOT`

可选向量配置：

- `EMBEDDING_API_KEY`
- `EMBEDDING_BASE_URL`
- `EMBEDDING_MODEL`

微调意图识别模型配置：

- `INTENT_MODEL_URL`
- `INTENT_MODEL_NAME`，默认 `default`
- `INTENT_MODEL_API_KEY`，按需填写
- `INTENT_MODEL_TIMEOUT`，默认 `120`

如果配置了 `INTENT_MODEL_URL`，`classify_intent` 会优先调用你部署的微调意图模型；如果调用失败，会自动回退到原有 `DeepSeek + INTENT_PROMPT` 方案。

## 启动

```powershell
$env:PYTHONPATH="src"
uvicorn app.main:app --reload
```

健康检查：

```powershell
curl http://127.0.0.1:8000/health
```

## 接口

### `POST /chat`

普通文本问答接口。

请求示例：

```json
{
  "session_id": "session-001",
  "query": "我的保单什么时候到期",
  "history": [],
  "metadata": {
    "user_id": "user_001"
  },
  "file_path": null,
  "image_path": null
}
```

### `POST /chat/upload`

文件或图片上传问答接口。

### `GET /health`

服务健康检查。

### `GET /demo/policies`

演示用户保单候选接口，用于前端在切换演示用户后动态拉取该客户在 Neo4j 中的真实保单号列表。

请求示例：

```text
GET /demo/policies?user_id=user_001
```

返回示例：

```json
{
  "customer_id": "CUST001",
  "policy_ids": ["POL001", "POL013"]
}
```

## 演示用户与真实保单联动

项目前端支持“演示用户”模式：

- 前端选择 `user_001`、`user_002` 等演示用户
- 后端自动将 `user_id` 映射为 `customer_id`
- 前端再通过 `/demo/policies` 拉取该客户在 Neo4j 中的真实保单号

这意味着：

- 前端保单下拉不再使用写死假数据
- 页面里看到的保单号会和后端图数据库查询结果保持一致

## Neo4j 种子数据

项目提供了保险图谱种子数据与导入脚本。

生成种子数据：

```powershell
python .\scripts\generate_insurance_seed_data.py
```

通过 `neo4j-admin` 导入：

```powershell
.\scripts\import_neo4j_admin.ps1 -Neo4jHome '你的Neo4j安装目录'
```

详细说明见 [data/neo4j_import/README.md](/d:/code/insurance_agent-main/data/neo4j_import/README.md:1)。

## GraphRAG

初始化和索引目录位于：

- [data/graphrag](/d:/code/insurance_agent-main/data/graphrag:1)

完成索引后，知识类问题会走 `GraphRAG` 本地或全局检索。

## 意图识别

当前意图识别支持两层：

1. 优先：微调意图识别模型
2. 回退：`DeepSeek` + 项目内 `INTENT_PROMPT`

运行时日志会打印：

- 微调模型请求输入
- 微调模型原始输出
- 解析后的 `intent` 和 `reason`
- 最终使用来源：`source=finetuned_model` 或 `source=deepseek`

## 前端说明

前端页面在 [web/index.html](/d:/code/insurance_agent-main/web/index.html:1)。

主要交互：

- 选择演示用户
- 自动刷新真实保单候选
- 输入问题并发起对话
- 切换演示用户时自动清空对话并重置 `session_id`

## 安全约束

- 仅允许只读 Cypher
- 执行前会校验危险语句
- 个人查询在有 `customer_id` 时会做保单/账户/理赔归属校验
- 不属于当前用户的数据不会返回

## 日志

默认日志目录：

- `logs/app.log`

## 目录概览

- `src/insurance_agent/app.py`：FastAPI 应用入口
- `src/insurance_agent/graph/`：LangGraph 主图与子图
- `src/insurance_agent/nodes/`：节点逻辑
- `src/insurance_agent/prompts/`：提示词
- `src/insurance_agent/services/`：模型、Neo4j、GraphRAG、身份映射等服务封装
- `web/`：前端页面
- `data/`：GraphRAG、Neo4j、微调数据集
- `scripts/`：种子数据生成与导入脚本

## 注意事项

- 需要稳定传入 `session_id`，否则无法保持多轮会话上下文
- 如果接了微调意图模型，请确保其返回严格 JSON
- 如果更换了 Neo4j 种子数据，前端演示用户对应的真实保单列表会随数据库结果变化
