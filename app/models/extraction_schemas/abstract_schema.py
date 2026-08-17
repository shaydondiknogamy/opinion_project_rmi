from typing import Any, Optional
from pydantic import BaseModel
from abc import ABC, abstractmethod
from app.models.results import ValidationResult
from app.models.document import DocProperties
from datetime import datetime

# Helper Function
def parse_names(name:str)->list[str]:
    """Parses a comma-separated string of names into a sorted list of trimmed names.

    Args:
        name (str): The comma-separated string of names.

    Returns:
        list[str]: A sorted list of trimmed names.
    """
    list_of_names = sorted([n.replace(" ","") for n in name.split(",")])
    return list_of_names

# Abstarct  Schema
class ExtractionScheme(BaseModel, ABC):
    """Abstract base class for document extraction schemas.

    This class defines the interface for checking the validity and business logic of extracted fields.
    """
    @abstractmethod
    async def check_validity(self, field_name: str, sent_value: Optional[Any] = None) -> ValidationResult:
        """Checks whether the extracted field value matches the expected value.

        Args:
            field_name (str): The name of the field to check.
            sent_value (Any): The value to compare against.

        Returns:
            ValidationResult: A result object indicating whether the values match.
        """
        value = getattr(self, field_name, None)
        
        # if field is not in the sent properties - exit early (no need to check a match)
        if not sent_value:
            return ValidationResult(status="success", message="Field does not exist in Sent properties")
        
        if isinstance(sent_value,str) and isinstance(value,str):
            if parse_names(value) == parse_names(sent_value):
                return ValidationResult(status="success", message="Sent value and extracted value successfully match")
            
        elif isinstance(sent_value,datetime) and isinstance(value,datetime):
            if value.date() == sent_value.date():
                return ValidationResult(status="success", message="Sent value and extracted value successfully match")
            
        
        if value == sent_value:
            return ValidationResult(status="success", message="Sent value and extracted value successfully match")
        return ValidationResult(status="failure", message="Sent value and extracted value failed to match")

    @abstractmethod
    async def check_logic(self, field_name: str, doc_props: 'DocProperties') -> ValidationResult :
        return ValidationResult(status="success", message=None)
