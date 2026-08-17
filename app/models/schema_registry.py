from app.models.extraction_schemas import IdCard, PrivateProposalForm
from app.models.coordinates import CoordinatesList

SCHEMA_MAPPER = {
    0: (CoordinatesList, "קואורדינטות"),
    1: (IdCard, "תעודת זהות"),
    # 2: (PrivateProposalForm, "טופס הצעה"),
}
