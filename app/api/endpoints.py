from app.config import settings
from pydantic import ValidationError
from opentelemetry import trace
from fastapi import APIRouter, HTTPException, status, BackgroundTasks, Request
from typing import List
import httpx
from app.models.michraz import Michraz, MichrazRequest, ProcessMichrazResponse, ProcessMichrazErrorResponse
from app.models.document import Document
from app.models.results import DocumentValidationResult
from fastapi.responses import JSONResponse
from app.src.pipeline_manager import PipelineManager
from app.src.logger import logger, set_log_context

tracer = trace.get_tracer(__name__)
router = APIRouter()

pipeline_manager = PipelineManager()


async def run_pipeline_worker(michraz: Michraz, client: httpx.AsyncClient):
    """Worker function to run the processing pipeline for a given michraz.

    Args:
        michraz (Michraz): The Michraz object containing the ID and fetched data.
        client (httpx.AsyncClient): The global AsyncClient.
    """
    await pipeline_manager.run_process(michraz, client)


@router.get(
    "/get_result/{doc_name}",
    response_model=DocumentValidationResult,
    responses={
        200: {"model": DocumentValidationResult},
        404: {
            "model": ProcessMichrazErrorResponse,
            "content": {
                "application/json": {"examples": {"NotFound": {"value": {"status": "error", "error_type": "not_found", "message": "The validation result for the specified document was not found."}}}}
            },
        },
        500: {
            "model": ProcessMichrazErrorResponse,
            "content": {
                "application/json": {"examples": {"InternalServerError": {"value": {"status": "error", "error_type": "internal_error", "message": "An unexpected error occurred on the server."}}}}
            },
        },
    },
)
async def get_result(doc_name: str):
    """
    Retrieves the validation result for a specific document.

    Args:
        doc_name (str): The name of the document.

    Returns:
        DocumentValidationResult: The validation result.

    Raises:
        HTTPException: 404 if the result is not found.
    """
    try:
        result = await DocumentValidationResult.get_by_doc_name(doc_name)
        if not result:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"status": "error", "error_type": "not_found", "message": f"Validation result for document '{doc_name}' not found."})

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting document result: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"status": "error", "error_type": "internal_error", "message": f"An unexpected error occurred on the server: \n {str(e)}"},
        )


@router.post(
    "/process-michraz",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=ProcessMichrazResponse,
    responses={
        202: {"model": ProcessMichrazResponse, "content": {"application/json": {"examples": {"SuccessResponse": {"value": {"status": "accepted", "message": "Process Accepted"}}}}}},
        400: {
            "model": ProcessMichrazErrorResponse,
            "content": {"application/json": {"examples": {"ValidationError": {"value": {"status": "error", "error_type": "validation_error", "message": "The provided michrazId is invalid."}}}}},
        },
        408: {
            "model": ProcessMichrazErrorResponse,
            "content": {"application/json": {"examples": {"TimeoutError": {"value": {"status": "error", "error_type": "timeout_error", "message": "The request to fetch michraz data timed out."}}}}},
        },
        422: {
            "model": ProcessMichrazErrorResponse,
            "content": {
                "application/json": {
                    "examples": {"UnprocessableEntity": {"value": {"status": "error", "error_type": "validation_error", "message": "The server cannot process the request due to a semantic error."}}}
                }
            },
        },
        500: {
            "model": ProcessMichrazErrorResponse,
            "content": {
                "application/json": {"examples": {"InternalServerError": {"value": {"status": "error", "error_type": "internal_error", "message": "An unexpected error occurred on the server."}}}}
            },
        },
    },
)
async def process_michraz(payload: MichrazRequest, request: Request, background_tasks: BackgroundTasks):
    """
    Triggers the processing pipeline for a specific Michraz.

    This endpoint accepts a michrazId, fetches the relevant tender data,
    and initiates a background process to extract text and validate the information.

    Args:
        request (MichrazRequest): The request body containing the michrazId.
        background_tasks (BackgroundTasks): FastAPI background tasks to run the pipeline worker.

    Returns:
        JSONResponse: A response indicating that the processing request has been accepted (202).

    Raises:
        HTTPException: 400 if a validation error occurs.
        HTTPException: 408 if the request times out.
        HTTPException: 422 if the content is unprocessable.
        HTTPException: 500 if an internal server error occurs.
    """
    
    set_log_context(michraz_id=payload.michrazId, doc_id="N/A")
    logger.info(f"Starts API request for Michraz: {payload.michrazId}")
    
    try:
        michraz = Michraz(michrazId=payload.michrazId)

        # 1. Fetch the michraz data synchronously inline within the request flow
        client = request.app.state.client
        await michraz.get_michraz_data(client)
        
        logger.debug(f"Michraz has {await michraz.get_number_of_documents()} documents")
        
    except httpx.TimeoutException as te:
        logger.warning(f"Timeout error: {te}")
        raise HTTPException(
            status_code=status.HTTP_408_REQUEST_TIMEOUT,
            detail={"status": "error", "error_type": "timeout_error", "message": "The request to fetch michraz data timed out."},
        )
    except ValueError as ve:
        logger.warning(f"Value error: {ve}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"status": "error", "error_type": "validation_error", "message": "The provided michrazId is invalid."},
        )
    except ValidationError as ve:
        logger.warning(f"Validation error: {ve}")
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"status": "error", "error_type": "validation_error", "message": "The server cannot process the request due to a schema validation error."},
        )

    except Exception as e:
        logger.error(f"Unexpected error during fetch: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"status": "error", "error_type": "internal_error", "message": f"An unexpected error occurred on the server: \n {str(e)}"},
        )

    # 2. If fetching succeeded, safely add the heavier processing task to the background
    background_tasks.add_task(run_pipeline_worker, michraz, request.app.state.client)

    return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content={"status": "accepted", "message": "Process Accepted"})
