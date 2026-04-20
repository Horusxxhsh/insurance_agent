from __future__ import annotations

import logging

import httpx

from insurance_agent.config import get_settings
from insurance_agent.utils.json_utils import extract_json

logger = logging.getLogger(__name__)

INTENT_FINETUNED_SYSTEM_PROMPT = """你是保险客服意图分类器。你的任务是根据历史、原始问题和改写后问题，将用户请求分类为以下三类之一：

- daily_qa：寒暄、感谢、确认、能力询问等日常对话。
- need_more_info：查询个人保单、账户、理赔、保费、到期日、余额、续保、赔付等信息，但当前仍缺少足以唯一定位对象的关键信息，如客户身份、保单号、账户号、理赔单号、明确产品名。
- knowledge_base：通用保险知识、明确产品说明、免责条款、保障责任、理赔流程、FAQ，或结合历史后已经具备足够定位信息可直接查询。

补充规则：
1. 如果上一轮刚要求补充信息，而当前输入是产品名、编号、保单号、账户号、理赔单号等，应优先视为对上一轮的补充。
2. 如果当前输入包含 POL、ACC、CLM、CUST 等唯一标识，通常判为 knowledge_base。
3. 如果历史中已经明确当前客户身份，则查询名下保单、理赔、账户列表等集合信息可判为 knowledge_base。
4. 如果历史中虽然已经明确客户身份，但仍需唯一定位某张保单、某个账户或某笔理赔，则判为 need_more_info。

只输出 JSON，格式必须为：
{"intent":"daily_qa|need_more_info|knowledge_base","reason":"简短原因"}

不要输出除 JSON 外的任何内容。"""


class IntentClassifierService:
    def __init__(self) -> None:
        settings = get_settings()
        self.url = settings.intent_model_url
        self.model = settings.intent_model_name
        self.api_key = settings.intent_model_api_key
        self.timeout = settings.intent_model_timeout

    @property
    def enabled(self) -> bool:
        return bool(self.url)

    def classify(self, *, history_text: str, original_query: str, rewritten_query: str) -> dict:
        if not self.enabled:
            raise RuntimeError("intent_model_not_configured")

        user_prompt_parts: list[str] = []
        if history_text:
            user_prompt_parts.append(f"历史：{history_text}")
        user_prompt_parts.append(f"原始问题：{original_query}")
        user_prompt_parts.append(f"改写后问题：{rewritten_query}")

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": INTENT_FINETUNED_SYSTEM_PROMPT},
                {"role": "user", "content": "\n".join(user_prompt_parts)},
            ],
        }
        logger.info(
            "intent_finetuned_model request | url=%s | model=%s | user_prompt=%s",
            self.url,
            self.model,
            payload["messages"][1]["content"],
        )

        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(self.url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()

        content = data["choices"][0]["message"]["content"]
        logger.info("intent_finetuned_model response | content=%s", content)
        parsed = extract_json(content)
        logger.info(
            "intent_finetuned_model parsed | intent=%s | reason=%s",
            parsed.get("intent"),
            parsed.get("reason"),
        )
        return parsed
