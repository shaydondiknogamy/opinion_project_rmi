import re
from typing import Type
from pydantic import BaseModel

def generate_system_prompt(model_class: Type[BaseModel], base_instruction: str) -> str:
    prompt_lines = []
    for field_name, field_info in model_class.model_fields.items():
        description = field_info.description or ""
        prompt_lines.append(f"- {field_name}: {description}")
    return f"{base_instruction}\n" + "\n".join(prompt_lines) + "\n\nReturn the result as a JSON object wrapped in markdown code blocks:\n```json\n<json>\n```"

def parse_json_output(text: str, model: Type[BaseModel]) -> BaseModel:
    match = re.search(r"```json\s*(.*?)\s*```", text, re.DOTALL)
    json_str = match.group(1) if match else text
    return model.model_validate_json(json_str)
