from __future__ import annotations

from volcenginesdkarkruntime import Ark

from insurance_agent.config import get_settings


class DoubaoVisionService:
    def __init__(self) -> None:
        settings = get_settings()
        self.client = Ark(
            base_url=settings.doubao_base_url,
            api_key=settings.doubao_api_key,
        )
        self.model = settings.doubao_vision_model

    def describe_image(self, image_base64: str, question: str) -> str:
        prompt = (
            "请详细描述这张保险相关图片，优先提取保单、金额、日期、条款、公司名称等信息。"
            f"用户问题：{question}"
        )
        response = self.client.responses.create(
            model=self.model,
            input=[
                {
                    "role": "user",
                    "content": [
                        {"type": "input_text", "text": prompt},
                        {
                            "type": "input_image",
                            "image_url": f"data:image/jpeg;base64,{image_base64}",
                        },
                    ],
                }
            ],
        )
        output_text = getattr(response, "output_text", None)
        if output_text:
            return output_text

        output = getattr(response, "output", None) or []
        parts: list[str] = []
        for item in output:
            content = getattr(item, "content", None) or []
            for part in content:
                text = getattr(part, "text", None)
                if text:
                    parts.append(text)
        if parts:
            return "\n".join(parts)
        return str(response)
