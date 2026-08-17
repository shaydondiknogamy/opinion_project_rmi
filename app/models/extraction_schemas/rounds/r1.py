from typing import Optional, Any
from datetime import datetime, date
from pydantic import Field
from ..abstract_schema import ExtractionScheme
from app.models.results import ValidationResult
from app.models.document import DocProperties


class IdCard(ExtractionScheme):
    """Extraction schema for an ID card.

    Attributes:
        Name (str): Name of the ID card holder.
        Mezhee (str): ID number.
        BirthDate (date): Birth date.
        SubType (Optional[int]): Sub-type of the document.
        MatziaAttachmentTypeCode (int): Document type code.
        MaritalStatus (Optional[str]): Marital status.
        SpouseName (Optional[str]): Spouse name.
        SpouseID (Optional[str]): Spouse ID.
        IdDate (date): Expiration date of the ID card.
    """

    # Name: str = Field(..., description=".השם המלא (כולל שם אמצעי) של בעל תעודת הזהות/דרכון בעברית כפי שהוא מופיע בתעודה. קודם השם משפחה ואז השם הפרטי", examples=["אביטבול מיכאל"])
    # Mezhee: str = Field(..., description="מספר תעודת זהות/דרכון ללא רווחים (כמחרוזת אחת)", examples=["029677689"])
    # BirthDate: datetime = Field(..., description="תאריך הלידה של בעל תעודת הזהות/דרכון", examples=["1973-01-11T00:00:00"])
    # SubType: int | None = Field(..., description="תת סוג מסמך", examples=[2])
    # MatziaAttachmentTypeCode: int = Field(..., description="סוג המסמך", examples=[1])
    # MaritalStatus: str | None = Field(..., description="מצב משפחתי של בעל תעודת הזהות/דרכון כפי שמופיע בספח.", examples=["נשוי"])
    # SpouseName: str | None = Field(..., description="השם המלא (כולל שם אמצעי) של בן או בת הזוג של בעל תעודת הזהות/דרכון כפי שמופיע בספח .", examples=["אביטבול דיטל"])
    # SpouseID: str | None = Field(..., description="מספר תעודת הזהות של בן או בת הזוג של בעל תעודת הזהות/דרכון כפי שמופיע בספח.", examples=["012345678"])
    # IdDate: datetime = Field(..., description="תאריך תוקף של תעודת הזהות/דרכון", examples=["2030-01-01T00:00:00"])
    Name: str = Field(..., description="The full last and first names (including middle names) of the ID/passport holder in Hebrew as it is written on the card.Check against the addendum (sefach) if exists. Last name first,midle names and then first name. Excract rom the fields of שם המשפחה and השם הפרטי fields ", examples=["משה גונן גפן מרים"])
    Mezhee: str = Field(..., description="ID/passport number without spaces (as a single string).", examples=["029677689"])
    BirthDate: datetime = Field(..., description="Birth date of the ID/passport holder.", examples=["1973-01-11T00:00:00"])
    SubType: int | None = Field(..., description="Document sub-type.", examples=[2])
    MatziaAttachmentTypeCode: int = Field(..., description="Document type.", examples=[1])
    MatzavMishpachti: int | None = Field(..., description="Marital status type based of the ID/passport holder as it appears in the addendum (sefach).", examples=["1"])
    Ishiyut1_Name: str | None = Field(..., description="The full last and first names (including middle names) of the spouse of the ID/passport holder in Hebrew as it appears in the addendum (sefach). look in the sections of : שם המשפחה של בן/בת הזוג and שם הפרטי של בן/בת הזוג", examples=["אביטבול דיטל"])
    Ishiyut1_Mezhee: str | None = Field(..., description="The ID number of the spouse of the ID/passport holder as it appears in the addendum (sefach).", examples=["012345678"])
    IdDate: datetime = Field(..., description="Expiration date of the ID/passport. Look for a field called : בתוקף עד", examples=["2030-01-01T00:00:00"])

    async def check_validity(self, field_name: str, sent_value: Optional[Any] = None) -> ValidationResult:
        """Checks whether the extracted field value matches the expected value.

        Args:
            field_name (str): The name of the field to check.
            sent_value (Any): The value to compare against.

        Returns:
            ValidationResult: A result object indicating whether the values match.
        """
        return await super().check_validity(field_name, sent_value)

    async def check_logic(self, field_name: str, doc_props: "DocProperties") -> ValidationResult:
        """Performs business logic validation for ID Card fields.

        Specifically checks if the person is 18 years or older when validating 'BirthDate'.

        Args:
            field_name (str): The name of the field to validate.

        Returns:
            ValidationResult: A result object indicating whether the business logic validation passed.
        """
        # LOGIC 1
        if field_name == "BirthDate":
            today = date.today()
            birth_date = self.BirthDate.date()
            age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
            if age < 18:
                return ValidationResult(status="failure", message="Age was checked and found as under 18")
            return ValidationResult(status="success", message="Age was checked and found as 18 or older")

        # LOGIC 2
        if field_name == "IdDate":
            if doc_props.SgiraDate is None:
                return ValidationResult(status="failure", message="Error in validation the Id expiration date")

            # Normalize dates to dates for comparison
            sgira_date = doc_props.SgiraDate.date()

            if self.IdDate.date() >= sgira_date:
                return ValidationResult(status="success", message="The expiration date of the Id was successfully found as valid")
            return ValidationResult(status="failure", message="The expiration date of the Id has expired")

        return ValidationResult(status="success", message=None)


class PrivateProposalForm(ExtractionScheme):
    """Extraction schema for a private proposal form.

    Attributes:
        Name (Optional[str]): Name of the partner.
        Mezhee (Optional[str]): ID number of the partner.
        BirthDate (Optional[datetime]): Birth date of the partner.
        IshiyutType (Optional[int]): Entity type.
        SgiraDate (Optional[datetime]): Tender closing date.
        MichrazID (int): Tender identification number.
        SubType (Optional[int]): Sub-type of the document.
        MatziaAttachmentTypeCode (int): Document type code.
        ShutafimIds (Optional[str]): Comma-separated partner IDs.
        ShutafimNames (Optional[str]): Comma-separated partner names.
        FileExtension (Optional[str]): File extension.
    """

    Name: Optional[str] = Field(default=None, description="שם השותף המשויך למסמך", examples=["יעקובי יעקב"])
    Mezhee: Optional[str] = Field(default=None, description="ת.ז / ח.פ בהתאם לסוג האישיות", examples=["18"])
    BirthDate: Optional[datetime] = Field(default=None, description="תאריך לידה (בשותף שהוא לא אדם השדה יהיה ריק-NULL)", examples=["2026-02-09"])
    IshiyutType: Optional[int] = Field(default=None, description="סוג האישיות (לדוגמה: אדם פרטי / חברה)", examples=[1])
    # Note: Updated to Required based on image (חובה: כן)
    SgiraDate: Optional[datetime] = Field(default=None, description="תאריך סגירת המכרז", examples=["2026-05-15"])
    MichrazID: int = Field(..., description="מספר המכרז", examples=[20250300])
    SubType: Optional[int] = Field(default=None, description="תת סוג מסמך", examples=[1])
    MatziaAttachmentTypeCode: int = Field(..., description="סוג המסמך", examples=[1])
    ShutafimIds: Optional[str] = Field(default=None, description="מזהי השותפים המשויכים למסמך בהפרדת פסיק", examples=["123456789,987654321"])
    ShutafimNames: Optional[str] = Field(default=None, description="שמות השותפים המשויכים למסמך בהפרדת פסיק", examples=["ישראל ישראלי,יעקב יעקובי"])
    FileExtension: Optional[str] = Field(default=None, description="סוג קובץ / סיומת המסמך", examples=["pdf"])

    async def check_validity(self, field_name: str, sent_value: Optional[Any] = None) -> ValidationResult:
        """Checks whether the extracted field value matches the expected value.

        Args:
            field_name (str): The name of the field to check.
            sent_value (Any): The value to compare against.

        Returns:
            ValidationResult: A result object indicating whether the values match.
        """
        return await super().check_validity(field_name, sent_value)

    async def check_logic(self, field_name: str, doc_props: "DocProperties") -> ValidationResult:
        """Performs business logic validation for Private Proposal Form fields.

        Args:
            field_name (str): The name of the field to validate.
            doc_props (DocProperties): The document properties.

        Returns:
            ValidationResult: A result object indicating whether the business logic validation passed.
        """
        return await super().check_logic(field_name, doc_props)


class OrganizationProposalForm(ExtractionScheme):
    """Extraction schema for an organization proposal form.

    Attributes:
        Name (Optional[str]): Name of the partner.
        Mezhee (Optional[str]): ID number of the partner.
        BirthDate (Optional[datetime]): Birth date of the partner.
        IshiyutType (Optional[int]): Entity type.
        SgiraDate (Optional[datetime]): Tender closing date.
        MichrazID (int): Tender identification number.
        SubType (Optional[int]): Sub-type of the document.
        MatziaAttachmentTypeCode (int): Document type code.
        ShutafimIds (Optional[str]): Comma-separated partner IDs.
        ShutafimNames (Optional[str]): Comma-separated partner names.
        FileExtension (Optional[str]): File extension.
    """

    Name: Optional[str] = Field(default=None, description="שם השותף המשויך למסמך", examples=["יעקובי יעקב"])
    Mezhee: Optional[str] = Field(default=None, description="ת.ז / ח.פ בהתאם לסוג האישיות", examples=["18"])
    BirthDate: Optional[datetime] = Field(default=None, description="תאריך לידה (בשותף שהוא לא אדם השדה יהיה ריק-NULL)", examples=["2026-02-09"])
    IshiyutType: Optional[int] = Field(default=None, description="סוג האישיות (לדוגמה: אדם פרטי / חברה)", examples=[1])
    # Note: Updated to Required based on image (חובה: כן)
    SgiraDate: Optional[datetime] = Field(default=None, description="תאריך סגירת המכרז", examples=["2026-05-15"])
    MichrazID: int = Field(..., description="מספר המכרז", examples=[20250300])
    SubType: Optional[int] = Field(default=None, description="תת סוג מסמך", examples=[1])
    MatziaAttachmentTypeCode: int = Field(..., description="סוג המסמך", examples=[1])
    ShutafimIds: Optional[str] = Field(default=None, description="מזהי השותפים המשויכים למסמך בהפרדת פסיק", examples=["123456789,987654321"])
    ShutafimNames: Optional[str] = Field(default=None, description="שמות השותפים המשויכים למסמך בהפרדת פסיק", examples=["ישראל ישראלי,יעקב יעקובי"])
    FileExtension: Optional[str] = Field(default=None, description="סוג קובץ / סיומת המסמך", examples=["pdf"])

    async def check_validity(self, field_name: str, sent_value: Optional[Any] = None) -> ValidationResult:
        """Checks whether the extracted field value matches the expected value.

        Args:
            field_name (str): The name of the field to check.
            sent_value (Any): The value to compare against.

        Returns:
            ValidationResult: A result object indicating whether the values match.
        """
        return await super().check_validity(field_name, sent_value)

    async def check_logic(self, field_name: str, doc_props: "DocProperties") -> ValidationResult:
        """Performs business logic validation for Organization Proposal Form fields.

        Args:
            field_name (str): The name of the field to validate.
            doc_props (DocProperties): The document properties.

        Returns:
            ValidationResult: A result object indicating whether the business logic validation passed.
        """
        return await super().check_logic(field_name, doc_props)
