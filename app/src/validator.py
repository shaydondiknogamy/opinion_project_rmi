import asyncio
import logging
from dataclasses import dataclass
from opentelemetry import trace
from opentelemetry.trace import format_span_id
from app.models.extraction_schemas import ExtractionScheme
from app.models.document import DocProperties
from app.models.results import PropertyValidationResult
from app.api.tracing import tracer_provider
from phoenix.client import AsyncClient
import httpx
from app.config import settings

logger = logging.getLogger(__name__)
tracer = tracer_provider.get_tracer(__name__)
# Pass the path to your local certificate

# 1. Create a custom HTTPX client to handle your specific SSL certificate
# (Because the Phoenix wrapper ignores base_url if you provide a custom client,
# you should assign the base_url directly on the httpx client).
custom_httpx_client = httpx.AsyncClient(
    base_url=settings.ARIZE_BASE_URL,  # Root URL only!
    # verify="D:/DocValidation/cert.pem",  # Path to your SSL cert
    verify=False
)

# 2. Pass the custom httpx client into Phoenix
px_client = AsyncClient(http_client=custom_httpx_client)


@dataclass
class DocumentValidator:
    """Validator for comparing extracted LLM data against expected document properties.

    Attributes:
        extracted_data (ExtractionScheme): The data extracted by the LLM.
        doc_properties (DocProperties): The expected properties of the document.
    """

    extracted_data: ExtractionScheme
    doc_properties: DocProperties
    root_span_id: str | None = None

    @tracer.chain
    async def validate_field(self, field_name: str) -> PropertyValidationResult:
        """Validates a single field across the documents assigned to this validator.

        Args:
            field_name (str): The name of the field to validate.

        Returns:
            PropertyValidationResult: The result of the validation for the specific field.
        """

        current_span = trace.get_current_span()
        if current_span and current_span.is_recording():
            current_span.update_name(f"validate field: {field_name}")

        sent_value = getattr(self.doc_properties, field_name, None)
        extracted_value = getattr(self.extracted_data, field_name, None)

        validation_check = await self.extracted_data.check_validity(field_name=field_name, sent_value=sent_value)

        bussiness_check = await self.extracted_data.check_logic(field_name=field_name, doc_props=self.doc_properties)

        # if we passed the validation check - it is the basic check
        if validation_check.status == "success":
            status = bussiness_check.status
            message = bussiness_check.message if bussiness_check.message else validation_check.message
        else:
            status = validation_check.status
            message = validation_check.message

        return PropertyValidationResult(
            PropertyName=field_name,
            SendValue=str(sent_value),
            ExtractValue=str(extracted_value),
            status=status,
            message=str(message),
        )

    async def run_validation_process(self) -> list[PropertyValidationResult]:
        """Runs the validation process for all fields in the extraction schema.

        Returns:
            list[PropertyValidationResult]: A list of validation results for all fields.
        """
        fields = self.extracted_data.__class__.model_fields.keys()
        tasks = [self.validate_field(field) for field in fields]
        results = await asyncio.gather(*tasks)

        if self.root_span_id:
            failures = [r for r in results if r.status != "success"]
            is_overall_success = len(failures) == 0
            explanation = "All fields validated successfully" if is_overall_success else f"Validation failed for: {', '.join([r.PropertyName for r in failures])}"

            await px_client.spans.add_span_annotation(
                span_id=self.root_span_id, annotation_name="Validation Status", annotator_kind="CODE", label="success" if is_overall_success else "fail", explanation=explanation
            )

        return results
