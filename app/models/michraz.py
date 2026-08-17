from typing import List, Dict, Optional, Any, Literal ,Self
from datetime import datetime
from pydantic import BaseModel, Field
from .document import Document
import httpx
from app.config import settings
from app.exceptions import DataFetchingError,EmptyContentError


class MichrazRequest(BaseModel):
    """Request model for processing a Michraz.

    Attributes:
        michrazId (str): The unique identifier of the michraz.
    """
    michrazId: str


class ProcessMichrazResponse(BaseModel):
    """Response model for successfully accepting a Michraz for processing.
    
    Attributes:
        status (str): The status of the request (e.g., "accepted").
        message (str): A message describing the result.
    """
    status: str
    message: str


class ProcessMichrazErrorResponse(BaseModel):
    """Response model for errors occurring during Michraz processing.
    
    Attributes:
        status (str): The status of the request (e.g., "error").
        error_type (str): The type of error (e.g., "validation_error", "runtime_error", "internal_error").
        message (str): A detailed error message.
    """
    status: str
    error_type: str
    message: str


class Michraz(BaseModel):

    """Represents a Michraz (tender) and its associated documents.

    Attributes:
        michrazId (str): The unique identifier of the michraz, must not be empty.
        michraz_data (Optional[List[Document]]): List of documents associated with this michraz.
    """
    michrazId: str = Field(..., min_length=1, description="The unique identifier of the michraz, must not be empty")
    michraz_data: Optional[List[Document]] = Field(default=None)

    async def get_michraz_data(self, client: httpx.AsyncClient) -> Self:
        """
        Fetches the main Michraz data from the API.

        Args:
            client (httpx.AsyncClient): The async HTTP client used to make the request.

        Returns:
            Self: The Michraz instance with populated michraz_data.
        """
        url = settings.GET_MICHRAZ_URL.format(michraz_id=self.michrazId)
        try:
            response = await client.get(url, headers={"DocumentAI_ApiKey": settings.API_KEY})
            response.raise_for_status()
            data = response.json()
            self.michraz_data = [Document(**doc) for doc in data]
        
            if not self.michraz_data:
                raise ValueError("Michraz data appears to be empty")

            return self
        
        except httpx.TimeoutException :
            raise
        except Exception as e:
            raise ValueError("Error in fetching michraz data")
        
    
    async def get_number_of_documents(self)->int:
        if self.michraz_data:
            return len(self.michraz_data)
        return 0
