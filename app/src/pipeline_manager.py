import asyncio
from app.api.tracing import tracer_provider
from opentelemetry.trace import format_span_id, get_current_span, StatusCode
from typing import List, Any
from dataclasses import dataclass, field
import time
from datetime import datetime
from app.models.schema_registry import SCHEMA_MAPPER
# from .extraction_agent.agent import ExtractionAgent
from .agents.extraction_pipeline import ExtractionAgent
from .validator import DocumentValidator
from app.models.michraz import Michraz
from app.models.document import Document
from app.models.results import DocumentValidationResult
from .logger import logger, time_execution, set_log_context
import httpx
from app.config import settings
from .document_loader import DocumentLoader
from app.exceptions import (
    EmptyContentError,
    DataFetchingError,
    DocumentTypeNotSupported,
    DocumentProcessingError,
    PropertyValidationFailure,
    ExtractionSchemaNotFound,
    LLMExtractionFailure,
    LLMGeneralFailure,
)

tracer = tracer_provider.get_tracer(__name__)


@dataclass
class PipelineManager:
    """Manager for coordinating the end-to-end document processing pipeline."""

    def __post_init__(self):
        self.pipeline = ExtractionAgent()

    @tracer.chain
    async def process_single_document(self, doc: Document, client: httpx.AsyncClient, root_span: Any = None) -> DocumentValidationResult:
        """Handles the end-to-end lifecycle for a single document.

        The process includes fetching the file content, extracting data using the LLM,
        and validating the extracted data against document properties.

        Args:
            doc (Document): The document object to process.
            client (httpx.AsyncClient): The async HTTP client used for fetching.
            root_span: The root span to update status on.

        Returns:
            DocumentValidationResult: The result of the extraction and validation process.
        """

        start_time = time.perf_counter()
        set_log_context(michraz_id=str(doc.Properties.MichrazID), doc_id=doc.DocName)
        span = get_current_span()

        root_span_id = None
        if root_span:
            root_span_id = format_span_id(root_span.get_span_context().span_id)

        # Set defaults
        list_of_properties = []

        try:
            # 1. Fetch
            await doc.get_doc_file(client)

            # 2. Extract
            loader = DocumentLoader()
            binary_content = doc.Base64Content

            # raise error of content is empty
            if not binary_content:
                raise EmptyContentError()

            file_ext = str(doc.Properties.FileExtension)
            raw_images = await loader.load_document(binary_content, file_ext)
            
            logger.info(f"File loaded successfully with file extentions of :{file_ext}")
            
            extracted_data = await self.pipeline.extract(
                schema_type=doc.Properties.MatziaAttachmentTypeCode,
                base64_images=raw_images,
            )

            # 3. Validate
            validator = DocumentValidator(extracted_data=extracted_data, doc_properties=doc.Properties, root_span_id=root_span_id)
            list_of_properties = await validator.run_validation_process()

            # if any of the property fields are empty -raise a poperty validation error
            if any(prop.status == "failure" for prop in list_of_properties):
                raise PropertyValidationFailure("One or more property validations failed")

            ErrorCode, ErrorMessage = None, None
            span.set_status(StatusCode.OK)
            if root_span:
                root_span.set_status(StatusCode.OK)

        except (
            EmptyContentError,
            DataFetchingError,
            DocumentTypeNotSupported,
            DocumentProcessingError,
            PropertyValidationFailure,
            ExtractionSchemaNotFound,
            LLMExtractionFailure,
            LLMGeneralFailure,
        ) as e:
            ErrorCode, ErrorMessage = e.get_error()
            span.set_status(StatusCode.ERROR)
            if root_span:
                root_span.set_status(StatusCode.ERROR)

        except Exception as e:
            logger.error(f"Error in process_single_document_flow for {doc.DocName}: {e}", exc_info=True)
            ErrorCode, ErrorMessage = 500, "General Application Error"
            span.set_status(StatusCode.ERROR)
            if root_span:
                root_span.set_status(StatusCode.ERROR)

        finally:
            end_time = time.perf_counter() - start_time
            validation_result = DocumentValidationResult(
                DocumentGuid=doc.DocName,
                Properties=list_of_properties,
                ErrorCode=ErrorCode,
                ErrorMessage=ErrorMessage,
                ProcessingTime=end_time,
                ExtractionDate=datetime.now(),
            )
            #
            # send to local TINYDB database
            await validation_result.save_results()

            # if not debbuging -send to MICHRAZIM DATABASE
            if not settings.APP_DEBUG:
                await validation_result.send_results()
            return validation_result

    @time_execution
    async def run_process(self, michraz: Michraz, client: httpx.AsyncClient, limiter: int = settings.APP_DOC_LIMIT) -> List[DocumentValidationResult]:
        """Launches concurrent processing for all documents in a michraz.

        Processes documents concurrently using a semaphore to limit the number of
        simultaneous requests and avoid rate limiting.

        Args:
            michraz (Michraz): The michraz object containing documents.
            client (httpx.AsyncClient): The async HTTP client for requests.
            limiter (int): Maximum number of documents to process.
                Defaults to app_config.APP_DOC_LIMIT.

        Returns:
            List[DocumentValidationResult]: A list of validation results for the processed documents.
        """
        if not michraz.michraz_data:
            logger.warning("No documents found in michraz_data to process.")
            return []

        docs_to_process = michraz.michraz_data
        # docs_to_process = [d for d in michraz.michraz_data if d.Properties.MatziaAttachmentTypeCode == 1 and d.DocName=="4D9E67EC-1971-4742-9766-D4E9F19D540D"]
        docs_to_process = [d for d in michraz.michraz_data if d.Properties.MatziaAttachmentTypeCode == 1]
        if limiter:
            limiter=min(len(docs_to_process),limiter)
            docs_to_process = docs_to_process[:limiter]

        print(len(docs_to_process))
        semaphore = asyncio.Semaphore(settings.APP_SEMAPHORE)

        async def sem_process(doc: Document):
            async with semaphore:
                _, type_of_doc = SCHEMA_MAPPER.get(doc.Properties.MatziaAttachmentTypeCode, (None, "טופס לא ידוע"))
                with tracer.start_as_current_span(type_of_doc, attributes={"DocName": doc.DocName, **doc.Properties.model_dump(mode="json")}) as span:
                    return await self.process_single_document(doc, client, root_span=span)

        tasks = [sem_process(doc) for doc in docs_to_process]
        responses = await asyncio.gather(*tasks)

        print("finished all")
        return responses
