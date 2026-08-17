import base64
import asyncio
from typing import List, Any
from pathlib import Path
from openai import AsyncOpenAI
from pydantic_ai.models.openai import OpenAIChatModel

from pydantic_ai.providers.openai import OpenAIProvider
from app.config import settings
from app.src.logger import logger, time_execution
from app.models.schema_registry import SCHEMA_MAPPER
from opentelemetry import trace
from pydantic_ai import BinaryContent
from app.src.agents.schema import ExtractionDeps
from app.src.agents.utils import parse_json_output
from app.src.agents.prep_agent import PrepAgent
from app.src.agents.schema import PreparationOutput
from app.src.agents.extract_agent import ExtractAgent

class ExtractionAgent:
    def __init__(self):
        self.model = OpenAIChatModel(
            model_name=settings.LLM_MODEL,
            provider=OpenAIProvider(
                base_url=settings.LLM_BASE_URL,
                api_key=settings.LLM_API_KEY,
            ),
        )
        self.prep_agent = PrepAgent(model=self.model)
        self.extract_agent = ExtractAgent(client=AsyncOpenAI(
            base_url=settings.LLM_BASE_URL,
            api_key=settings.LLM_API_KEY,
        ))

    @time_execution
    async def extract(self, schema_type: int, base64_images: List[str], prompt: str | None = None) -> Any:
        # 1. Resolve Schema
        schema_info = SCHEMA_MAPPER.get(schema_type)
        if not schema_info:
            raise ValueError(f"Extraction schema for type {schema_type} not found in SCHEMA_MAPPER")
        ExtractionModel, _ = schema_info

        # 3. Prepare Initial Input
        raw_bytes_list = []

        initial_user_prompt_content: List[Any] = ["Execute image preparation for the following items:"]

        for idx, b64_str in enumerate(base64_images):
            img_bytes = base64.b64decode(b64_str)
            raw_bytes_list.append(img_bytes)
            initial_user_prompt_content.append(BinaryContent(data=img_bytes, media_type="image/png"))
            initial_user_prompt_content.append(f"Image Index Reference: {idx}")

        deps = ExtractionDeps(active_images=raw_bytes_list)

        # 4. Phase 1: Preparation
        prep_result = await self.prep_agent.run(initial_user_prompt_content, deps)
        self._log_results(prep_result, "Prep Agent")
        
        final_indices = parse_json_output(prep_result.output, PreparationOutput).image_indices

        # 5. Phase 2: Extraction
        final_user_prompt_content: List[Any] = []
        for idx in final_indices:
            if 0 <= idx < len(deps.active_images):
                img_bytes = deps.active_images[idx]
                final_user_prompt_content.append(BinaryContent(data=img_bytes, media_type="image/png"))
            else:
                logger.warning(f"Prep agent returned out-of-range image index: {idx}")

        if prompt:
            final_user_prompt_content.append(prompt)

        current_span = trace.get_current_span()
        if current_span and current_span.is_recording():
            current_span.update_name(f"Extracting by: {ExtractionModel.__name__}")

        # final_user_prompt_content.append("Extract data from the following prepared images:")
        result = await self.extract_agent.run(final_user_prompt_content, ExtractionModel)
        
        return parse_json_output(result, ExtractionModel)

    def _log_results(self, result: Any, agent_name: str):
        from pydantic_ai.messages import ThinkingPart, TextPart, ToolCallPart
        for msg in result.all_messages():
            if hasattr(msg, "parts"):
                for part in msg.parts:
                    if isinstance(part, ThinkingPart):
                        thinking_content = part.content or (part.provider_details.get("raw_content") if hasattr(part, "provider_details") and part.provider_details else None)
                        if thinking_content:
                            logger.info(f"?? [{agent_name} Thinking]:\n{thinking_content}")
                    elif isinstance(part, TextPart) and part.content:
                        logger.info(f"?? [{agent_name} Message]: {part.content}")
                    elif isinstance(part, ToolCallPart):
                        logger.info(f"??? [{agent_name} Executing Tool]: {part.tool_name} with args: {part.args}")
