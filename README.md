# 保险客服 Agent

基于 `LangChain` + `LangGraph` 的保险客服 Agent，采用“主图 + 子图”状态路由架构：

- 主图：查询改写、意图识别、主路由、文件/图片处理、幻觉检测
- 子图：知识库问题拆解、Neo4j 结构化检索、GraphRAG 非结构化检索、答案生成

## 安装

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

将 `.env.example` 复制为 `.env` 后填写：

- `DEEPSEEK_API_KEY`
- `DOUBAO_API_KEY`
- `NEO4J_URI`
- `NEO4J_USERNAME`
- `NEO4J_PASSWORD`
- `GRAPHRAG_ROOT`
- 如需单独指定向量接口，可额外填写 `EMBEDDING_API_KEY`、`EMBEDDING_BASE_URL`、`EMBEDDING_MODEL`

## 运行

```bash
set PYTHONPATH=src
uvicorn app.main:app --reload
```

接口：

- `GET /health`
- `POST /chat`

## Neo4j 种子数据

项目已提供一套保险图谱示例数据生成与 `neo4j-admin` 批量导入脚本：

```powershell
python .\scripts\generate_insurance_seed_data.py
.\scripts\import_neo4j_admin.ps1 -Neo4jHome '你的Neo4j安装目录'
```

详细说明见 `data/neo4j_import/README.md:1`。

请求示例：

```json
{
  "session_id": "user-001-session-001",
  "query": "我的保险什么时候到期",
  "history": [],
  "metadata": {
    "customer_id": "C001",
    "policy_no": "P1001"
  },
  "file_path": null,
  "image_path": null
}
```

## 注意

- 本项目默认只允许只读 Cypher 查询
- `GraphRAG` 需提前准备索引目录
- 图片理解使用豆包 `Seed 1.6`
- 除多模态外，文本能力统一走 `DeepSeek`
- 主图已接入 `LangGraph checkpoint`，调用时必须传入稳定的 `session_id`
- 应用日志默认写入 `logs/app.log`
# insurance_agent
