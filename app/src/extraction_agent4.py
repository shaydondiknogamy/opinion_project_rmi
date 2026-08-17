import io
import base64
import asyncio
import json
import re
from typing import List, Any

from dataclasses import dataclass
from PIL import Image

Image.MAX_IMAGE_PIXELS = None

from pydantic import BaseModel
from pydantic_ai import Agent, RunContext, BinaryContent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai import ModelSettings
from pydantic_ai.messages import ThinkingPart, TextPart, ToolCallPart
from app.config import settings
from app.src.logger import logger, time_execution
from app.models.schema_registry import SCHEMA_MAPPER
from opentelemetry import trace


# Gemma 4 vision token budget. Supported: 70, 140, 280 (default), 560, 1120.
# Document reading wants the top of the range; the server must be started with a
# ceiling at least this high (hf_overrides.vision_soft_tokens_per_image) or the
# per-request value is capped silently.
VISION_TOKEN_BUDGET = getattr(settings, "VISION_TOKEN_BUDGET", 1120)


# =====================================================================
# 1. RUNTIME LIVE STATE MANAGER
# =====================================================================
@dataclass
class ExtractionDeps:
    """
    Maintains the fluid state of the images during the agent's run.
    As tools mutate these bytes, the updates cascade to subsequent tools.
    """

    active_images: List[bytes]


def generate_system_prompt(model_class: type[BaseModel], base_instruction: str) -> str:
    """Generates a system prompt based on the Pydantic model's fields and descriptions."""
    prompt_lines = []
    for field_name, field_info in model_class.model_fields.items():
        description = field_info.description or ""
        prompt_lines.append(f"- {field_name}: {description}")
    
    instruction = f"{base_instruction}\n" + "\n".join(prompt_lines)
    instruction += "\n\nYour final answer must be a valid JSON structure formatted as:\n```json\n<json>\n```"
    return instruction


def _load_image(raw_bytes: bytes) -> Image.Image:
    """Opens image bytes and normalises the mode so PNG encoding cannot fail."""
    img = Image.open(io.BytesIO(raw_bytes))
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    return img


def _dump_image(img: Image.Image) -> bytes:
    buffered = io.BytesIO()
    img.save(buffered, format="PNG")
    return buffered.getvalue()


# =====================================================================
# 2. EXTRACTION AGENT
# =====================================================================
class ExtractionAgent:
    def __init__(self):

        self.model = OpenAIChatModel(
            model_name=settings.LLM_MODEL,
            provider=OpenAIProvider(
                base_url=settings.LLM_BASE_URL,
                api_key=settings.LLM_API_KEY,
            ),
        )

    def _get_agent(self, model_class: type[BaseModel], system_prompt: str):
        """Creates a Pydantic AI agent configured for the specific extraction model."""
        return Agent(
            self.model,
            deps_type=ExtractionDeps,
            # output_type removed to receive raw text for manual JSON parsing
            system_prompt=system_prompt,
            model_settings=ModelSettings(
                temperature=settings.LLM_TEMPERATURE,
                extra_body={
                    "chat_template_kwargs": {"enable_thinking": settings.LLM_THINKING},
                    "skip_special_tokens": False,
                    "mm_processor_kwargs": {"max_soft_tokens": VISION_TOKEN_BUDGET},
                },
            ),
        )

    async def crop_document(self, ctx: RunContext[ExtractionDeps], image_index: int, coords: List[int]) -> BinaryContent:
        """
        Isolates one inner document from the image it was scanned or photographed inside.

        Use this to separate a document from its background: a תעודת זהות, a ספח, a דרכון,
        a certificate or form lying on a desk, a card resting on other papers. Call it once
        per document. If one image holds an ID card and its ספח side by side, that is two
        separate calls.

        Box the document WHOLE — all four edges including its printed border, with roughly
        5% margin so no printed character sits on the crop edge. Do NOT crop a fragment, a
        single field, a table, a paragraph, or one half of a card. Do NOT crop an image that
        already contains exactly one document filling the frame; use it as it is.

        Orientation does not matter here. A sideways card is cropped by its own bounding box
        and straightened afterwards with rotate_document.

        Args:
            ctx: The runtime context (automatically handled, do not pass explicitly).
            image_index: The 0-based index of the target image to crop.
            coords: A list of 4 integers [ymin, xmin, ymax, xmax], normalised to a strict
                    0-1000 scale where 0 is top/left and 1000 is bottom/right. Values
                    outside that range are clamped.

        Returns:
            BinaryContent: The cropped image data.

        Side Effects:
            The crop is appended to the end of the active images list. To operate on it
            further, use its new index (the latest/highest index), not the index of the
            page it came from.
        """
        if not 0 <= image_index < len(ctx.deps.active_images):
            raise ValueError(f"Invalid image_index: {image_index}. Valid indices are 0 to {len(ctx.deps.active_images) - 1}.")

        if len(coords) != 4:
            raise ValueError(f"coords must hold exactly 4 integers [ymin, xmin, ymax, xmax], got {len(coords)}.")

        def _process_crop():
            try:
                raw_bytes = ctx.deps.active_images[image_index]
                img = _load_image(raw_bytes)
                width, height = img.size

                # Clamp rather than rescale. A single out-of-range value must not shift the
                # other three, which is what inferring an alternate scale would do.
                ymin_r, xmin_r, ymax_r, xmax_r = [max(0, min(1000, int(c))) for c in coords]
                scale = 1000.0

                xmin = int((xmin_r / scale) * width)
                ymin = int((ymin_r / scale) * height)
                xmax = int((xmax_r / scale) * width)
                ymax = int((ymax_r / scale) * height)

                left, right = min(xmin, xmax), max(xmin, xmax)
                top, bottom = min(ymin, ymax), max(ymin, ymax)

                if right - left < 2 or bottom - top < 2:
                    raise ValueError(f"Degenerate crop box {coords} — the region has no area. Widen it and try again.")

                cropped_img = img.crop((left, top, right, bottom))
                return _dump_image(cropped_img)
            except Exception as e:
                logger.error(f"Crop operation failed: {e}")
                raise e

        updated_bytes = await asyncio.to_thread(_process_crop)

        # Append the processed image to the state so future operations can use it
        ctx.deps.active_images.append(updated_bytes)

        # Returning BinaryContent lets the LLM visually inspect its crop in the next turn
        return BinaryContent(data=updated_bytes, media_type="image/png")

    async def rotate_document(self, ctx: RunContext[ExtractionDeps], image_index: int, rotate_degrees_clockwise: int) -> BinaryContent:
        """
        Rotates an image in quarter turns to correct gross orientation.

        Pass the rotation needed to bring the document upright, measured CLOCKWISE. The tool
        applies exactly the angle you give it; it does not work out the orientation for you.
        Find where the TOP of the document currently sits:

            top is against the LEFT edge             ->   90
            top is at the BOTTOM (upside down)       ->  180
            top is against the RIGHT edge            ->  270
            top is already at the top                ->  do not call this tool

        On a תעודת זהות or דרכון the top is the edge carrying the printed header
        (מדינת ישראל / תעודת זהות), with the photo below it.

        These documents are in Hebrew, which reads right-to-left. Do NOT infer orientation
        from the direction the text runs — a correctly oriented Hebrew document reads
        right-to-left and that says nothing about which way is up. Use the header and photo.

        This tool cannot correct a tilt of a few degrees, and it does not make small text
        more readable.

        Args:
            ctx: The runtime context (automatically handled, do not pass explicitly).
            image_index: The 0-based index of the target image to rotate.
            rotate_degrees_clockwise: Strictly one of 90, 180, 270.

        Returns:
            BinaryContent: The rotated image data as a PNG.

        Side Effects:
            The result is appended to the end of the active images list; use its new index
            for anything further. Rotating by 90 or 270 swaps the image's width and height,
            so any 0-1000 coordinates worked out against the original no longer map to the
            same region in the result.

        Raises:
            ValueError: If image_index is invalid or the angle is not 90, 180, or 270.
        """
        if not 0 <= image_index < len(ctx.deps.active_images):
            raise ValueError(f"Invalid image_index: {image_index}. Valid indices are 0 to {len(ctx.deps.active_images) - 1}.")

        # Enforce strict validation so the agent can self-correct if it hallucinates an angle
        if rotate_degrees_clockwise not in (90, 180, 270):
            raise ValueError(f"Unsupported rotation angle: {rotate_degrees_clockwise}°. Tool only supports 90, 180, or 270 degrees.")

        def _process_rotate():
            try:
                raw_bytes = ctx.deps.active_images[image_index]
                img = _load_image(raw_bytes)

                # PIL's Transpose constants are COUNTER-clockwise, so the clockwise angle the
                # caller passes maps to its complement: 90 CW -> ROTATE_270, 270 CW ->
                # ROTATE_90. 180 is symmetric. transpose() handles quarter turns without loss.
                if rotate_degrees_clockwise == 90:
                    rotated_img = img.transpose(Image.Transpose.ROTATE_270)
                elif rotate_degrees_clockwise == 180:
                    rotated_img = img.transpose(Image.Transpose.ROTATE_180)
                else:  # 270
                    rotated_img = img.transpose(Image.Transpose.ROTATE_90)

                return _dump_image(rotated_img)
            except Exception as e:
                logger.error(f"Rotation operation failed: {e}")
                raise e

        updated_bytes = await asyncio.to_thread(_process_rotate)
        ctx.deps.active_images.append(updated_bytes)

        return BinaryContent(data=updated_bytes, media_type="image/png")

    @time_execution
    async def extract(self, schema_type: int, base64_images: List[str], prompt: str | None = None) -> Any:
        """
        Pre-processes images using tools and then extracts structured data based on schema_type.
        """
        # 1. Resolve Schema
        schema_info = SCHEMA_MAPPER.get(schema_type)
        if not schema_info:
            raise ValueError(f"Extraction schema for type {schema_type} not found in SCHEMA_MAPPER")

        ExtractionModel, _ = schema_info

        # 2. Setup Prompt
        try:
            system_prompt_content = settings.LLM_SYSTEM_PROMPT.read_text(encoding="utf-8")
        except Exception as e:
            logger.error(f"Failed to read system prompt file: {e}")
            system_prompt_content = ""

        system_prompt = generate_system_prompt(ExtractionModel, system_prompt_content)

        # 3. Prepare Input
        # Gemma 4 performs better with image content placed before its accompanying text,
        # so each image leads and its index caption follows.
        raw_bytes_list = []
        user_prompt_content: List[str | BinaryContent] = ["Execute extraction for the following items:"]

        for idx, b64_str in enumerate(base64_images):
            img_bytes = base64.b64decode(b64_str)
            raw_bytes_list.append(img_bytes)
            user_prompt_content.append(BinaryContent(data=img_bytes, media_type="image/png"))
            user_prompt_content.append(f"Image Index Reference: {idx}")

        if prompt:
            user_prompt_content.append(prompt)

        # 4. Run Agent
        agent = self._get_agent(ExtractionModel, system_prompt)
        agent.tool(self.crop_document)
        agent.tool(self.rotate_document)

        current_span = trace.get_current_span()
        if current_span and current_span.is_recording():
            current_span.update_name(f"Extracting by: {ExtractionModel.__name__}")

        deps = ExtractionDeps(active_images=raw_bytes_list)

        result = await agent.run(user_prompt=user_prompt_content, deps=deps)

        for msg in result.all_messages():
            if not hasattr(msg, "parts"):
                continue

            for part in msg.parts:
                # 1. Capture internal reasoning blocks (The Thinking Part)
                if isinstance(part, ThinkingPart):
                    # vLLM/OSS models stash the actual text in provider_details['raw_content']
                    thinking_content = part.content

                    if not thinking_content and hasattr(part, "provider_details") and part.provider_details:
                        thinking_content = part.provider_details.get("raw_content")

                    if thinking_content:
                        logger.info(f"🧠 [Agent Thinking Process]:\n{thinking_content}")

                # 2. Capture regular conversational thoughts/responses
                elif isinstance(part, TextPart) and part.content:
                    logger.info(f"💬 [Agent Message Response]: {part.content}")

                # 3. Capture tool trigger selections
                elif isinstance(part, ToolCallPart):
                    logger.info(f"🛠️ [Agent Executing Tool]: {part.tool_name} with args: {part.args}")
        
        # 5. Parse final answer as JSON
        final_text = result.output
        if not isinstance(final_text, str):
             raise ValueError(f"Expected final agent response to be a string, got {type(final_text)}")

        # Extract content between ```json and ```
        json_match = re.search(r"```json\s*(.*?)\s*```", final_text, re.DOTALL)
        if json_match:
            json_string = json_match.group(1)
        else:
            # Fallback: if no code blocks, try to find the first '{' and last '}'
            start_idx = final_text.find('{')
            end_idx = final_text.rfind('}')
            if start_idx != -1 and end_idx != -1:
                json_string = final_text[start_idx:end_idx+1]
            else:
                logger.error(f"Could not find valid JSON block in agent response: {final_text}")
                raise ValueError("Agent response did not contain a valid JSON structure.")

        try:
            return ExtractionModel.model_validate_json(json_string)
        except Exception as e:
            logger.error(f"Failed to parse JSON into Pydantic model {ExtractionModel.__name__}: {e}\nJSON content: {json_string}")
            raise e
