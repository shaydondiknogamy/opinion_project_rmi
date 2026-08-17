from typing import Literal
import json
import uuid
from pydantic import BaseModel, Field
from datetime import datetime
from asynctinydb import TinyDB,Query
import os
import httpx
from app.config import settings
from app.src.logger import logger


db_dir = settings.DB_DIR
if not os.path.exists(db_dir):
    os.makedirs(db_dir)
db_path = os.path.join(db_dir, settings.DB_NAME)
db = TinyDB(db_path)


class ValidationResult(BaseModel):
    """The result of a general validation check.

    Attributes:
        status (Literal["success", "failure","notice]): The validation status.
        message (str | None): Detailed validation message.
    """
    status: Literal["success", "failure", "notice"] = Field(..., description="The validation status (e.g., success, failure)")
    message: str | None = Field(..., description="Detailed validation message")


class PropertyValidationResult(BaseModel):
    """The result of validating a specific property of a document.

    Attributes:
        PropertyName (str): The name of the property being validated.
        SendValue (str): The expected value sent for validation.
        ExtractValue (str): The actual value extracted from the document.
        status (Literal["success", "failure"]): The validation status.
        message (str): Detailed validation message.
    """
    PropertyName: str = Field(..., description="The name of the property being validated")
    SendValue: str = Field(..., description="The value sent for validation")
    ExtractValue: str = Field(..., description="The value extracted from the document")
    status: Literal["success", "failure","notice"] = Field(..., description="The validation status (e.g., success, failure)")
    message: str = Field(..., description="Detailed validation message")


class DocumentValidationResult(BaseModel):
    """A database model representing the validation result of a document.

    Attributes:
        RequestId (str): The unique identifier of the validation request.
        DocumentGuid (str): The name of the validated document.
        Properties (list[PropertyValidationResult]): The list of property validation results.
        ErrorCode (int | None): Error code if processing failed.
        ErrorMessage (str | None): Error message if processing failed.
        ProcessingTime (float): Total time it took for processing the document extraction.
        ExtractionDate (datetime): The datetime the extraction process ended.
    """
    RequestId: str = Field(default_factory=lambda: str(uuid.uuid4()), description="The unique identifier of the validation request")
    DocumentGuid: str = Field(description="The name of the validated document")
    Properties: list[PropertyValidationResult] = Field(default=[], description="The list of property validation results")
    ErrorCode: int | None = Field(default=None, description="Error code if processing failed")
    ErrorMessage: str | None = Field(default=None, description="Error message if processing failed")
    ProcessingTime: float = Field(description="Total time it took for processing the document extraction")
    ExtractionDate: datetime = Field(description="The datetime the extraction process ended")

    async def save_results(self):
        """Saves the validation results to the local TinyDB document database.

        Creates the database directory if it does not exist, then
        inserts the current instance's data into the JSON database.
        """
        # db_dir = settings.DB_DIR
        # if not os.path.exists(db_dir):
        #     os.makedirs(db_dir)
        # db_path = os.path.join(db_dir, settings.DB_NAME)
        # db = TinyDB(db_path)
        await db.insert(self.model_dump(mode="json"))

    async def send_results(self):
        """Sends the validation results to a remote API endpoint.
        """
        try:
            # Convert Properties to a list of JSON strings
            payload = self.model_dump(mode="json")
            if "Properties" in payload and isinstance(payload["Properties"], list):
                payload["Properties"] = [json.dumps(p) for p in payload["Properties"]]

            async with httpx.AsyncClient(timeout=30,verify=False) as client:
                response = await client.post(
                    settings.RESULTS_URL,
                    json=payload,
                    headers={"DocumentAI_ApiKey": settings.API_KEY}
                )
                response.raise_for_status()
                logger.info(f"Successfully sent results to {settings.RESULTS_URL} for RequestId: {self.RequestId}")
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error occurred while sending results to {settings.RESULTS_URL}: {e}")
        except Exception as e:
            logger.error(f"Unexpected error occurred while sending results to {settings.RESULTS_URL}: {e}")

    @classmethod
    async def get_by_doc_name(cls, doc_name: str) -> "DocumentValidationResult | None":
        """Retrieves a validation result by the document name.

        Args:
            doc_name (str): The name of the document to search for.

        Returns:
            DocumentValidationResult | None: The result if found, otherwise None.
        """

        db_dir = settings.DB_DIR
        db_path = os.path.join(db_dir, settings.DB_NAME)
        if not os.path.exists(db_path):
            return None
        db = TinyDB(db_path)
        q = Query()
        results = await db.search(q.DocName == doc_name)
        return cls(**results[0]) if results else None
