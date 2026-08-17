from dataclasses import dataclass
from typing import List, Union, Type, Any
import base64
from pydantic import BaseModel
from app.config import settings
from .utils import generate_system_prompt

@dataclass
class ExtractAgent:
    client: Any

    async def run(self, user_prompt: List[Union[str, Any]], extraction_model: Type[BaseModel]):
        base_prompt = settings.LLM_EXTRACTION_SYSTEM_PROMPT.read_text(encoding="utf-8")
        system_prompt = generate_system_prompt(extraction_model, f"{base_prompt}\n\nExtract the requested data from the provided prepared images.")
        
        content = []
        for item in user_prompt:
            if isinstance(item, str):
                content.append({"type": "text", "text": item})
            elif hasattr(item, "data") and hasattr(item, "media_type"):
                # Handle BinaryContent-like objects
                b64_data = base64.b64encode(item.data).decode("utf-8")
                content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:{item.media_type};base64,{b64_data}"}
                })
            else:
                content.append({"type": "text", "text": str(item)})

        content.append({"type": "text", "text":system_prompt})
        response = await self.client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                # {"role": "system", "content": system_prompt},
                {"role": "user", "content": content},
                
            ],
            temperature=settings.LLM_TEMPERATURE,
            extra_body={
                "chat_template_kwargs": {"enable_thinking": True},
                "skip_special_tokens": False,
                # "mm_processor_kwargs": {"max_soft_tokens": 1120},
            },
        )
        
        
        return response.choices[0].message.content
