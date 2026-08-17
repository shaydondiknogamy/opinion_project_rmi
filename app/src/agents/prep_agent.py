from dataclasses import dataclass
from typing import List, Union
from pydantic_ai import Agent, ModelSettings, BinaryContent
from pydantic_ai.models.openai import OpenAIChatModel
from app.config import settings
from .schema import ExtractionDeps, PreparationOutput
from .tools import crop_document, rotate_document, view_image
from .utils import generate_system_prompt




@dataclass
class PrepAgent:
    model: OpenAIChatModel

    async def run(self, user_prompt: List[Union[str, BinaryContent]], deps: ExtractionDeps):
        try:
            system_prompt_base = settings.LLM_SYSTEM_PROMPT.read_text(encoding="utf-8")
        except Exception:
            system_prompt_base = ""
        
        system_prompt = generate_system_prompt(PreparationOutput, f"{system_prompt_base}\n\nExtract the requested data from the provided prepared images.")

        agent = Agent(
            self.model,
            deps_type=ExtractionDeps,
            output_type=str,
            system_prompt=system_prompt,
            model_settings=ModelSettings(
                temperature=settings.LLM_TEMPERATURE,
                extra_body={
                    "chat_template_kwargs": {"enable_thinking": settings.LLM_THINKING},
                    "skip_special_tokens": False,
                    "mm_processor_kwargs": {"max_soft_tokens": 1120},
                },
            ),
        )
        agent.tool(crop_document)
        agent.tool(rotate_document)
        agent.tool(view_image)
        
        return await agent.run(user_prompt=user_prompt, deps=deps)
