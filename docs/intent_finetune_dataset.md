# Intent 微调数据集说明

## 范围

当前运行时的 `classify_intent` 节点并不会让模型判断 `file_qa` 和 `image_qa`。

在 [src/insurance_agent/nodes/main_nodes.py](D:\code\insurance_agent-main\src\insurance_agent\nodes\main_nodes.py:204) 中：

- 如果存在 `uploaded_file_path`，直接返回 `file_qa`
- 如果存在 `uploaded_image_path`，直接返回 `image_qa`
- 只有其余请求才会调用模型做意图分类

因此当前这份微调种子集只覆盖三类：

- `daily_qa`
- `need_more_info`
- `knowledge_base`

这比直接做五分类更贴近现网逻辑，也更容易先把主要误判点打稳。

## 文件

- 种子数据集：`data/intent_finetune_seed.jsonl`

每一行都是一个独立 JSON 对象，包含：

- `messages`: 可直接映射到常见 chat-style SFT 格式
- `metadata.id`: 样本唯一 ID
- `metadata.label`: 金标标签
- `metadata.scenario`: 样本场景标签，便于分桶评估
- `completion`: 结构化目标输出

## 标注原则

`daily_qa`

- 问候、感谢、告别、确认在线、轻量能力咨询
- 不应混入具体保险事实查询

`need_more_info`

- 问的是个人具体保单、账户、理赔、保费、余额、到期、续保、是否可赔
- 但缺少唯一定位信息
- 缺失信息通常包括保单号、账户号、理赔单号、明确产品名

`knowledge_base`

- 通用产品说明、免责条款、理赔流程、FAQ、状态字典
- 或者用户已经提供足以定位的关键信息，例如 `POLxxx`、`ACCxxx`、`CLMxxx`
- 也包含“上一轮在追问，本轮补齐关键信息”的多轮恢复样本

## 下一步建议

1. 从线上日志抽取最近 500 到 2000 条真实 `query / rewritten_query / history / final intent`。
2. 先人工复核高风险边界样本：
   - `need_more_info` vs `knowledge_base`
   - 多轮补充信息恢复
   - 口语化模糊问法
3. 保持类别尽量平衡，尤其补足 `need_more_info` 的反例。
4. 单独留出验证集，建议按 `scenario` 分层抽样，而不是纯随机切分。

## 推荐补充的难例

- 用户提到产品名，但其实在问自己那一张具体保单
- 用户没有保单号，但有客户号或账户号
- 上一轮在追问，本轮只回复一个短实体
- 同时出现产品名和唯一编号时，应优先学习唯一编号的定位作用
- 能力咨询和真实查询之间的边界句式

## 训练前检查

在开始训练前，至少校验：

- 每行都是合法 JSON
- `metadata.label` 与 `completion.intent` 一致
- 三个标签名称完全一致
- 不存在空字符串 `original_query` / `rewritten_query`
- 历史样本的 `history` 书写格式保持统一
