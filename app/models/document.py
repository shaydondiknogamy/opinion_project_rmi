from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict
from pydantic.types import Base64Bytes
from app.config import settings
import httpx

import binascii
from app.exceptions import DataFetchingError


class DocProperties(BaseModel):
    """Properties associated with a document.

    Attributes:
        Name (Optional[str]): The name of the partner associated with the document.
        Mezhee (Optional[str]): ID number (T.Z / H.P) depending on the entity type.
        BirthDate (Optional[date]): Birth date of the partner.
        IshiyutType (Optional[int]): Entity type (e.g., private individual or company).
        MatzavMishpachti (Optional[int]): Marital status.
        SgiraDate (Optional[datetime]): The closing date of the tender (Michraz).
        MichrazID (int): The identification number of the tender.
        SubType (Optional[int]): Sub-type of the document.
        MatziaAttachmentTypeCode (int): The document type code.
        ShutafimIds (Optional[str]): Comma-separated IDs of partners associated with the document.
        ShutafimNames (Optional[str]): Comma-separated names of partners associated with the document.
        FileExtension (Optional[str]): The file extension of the document.
        shemYeshuv (Optional[str]): Settlement name.
        KodYeshuv (Optional[int]): Settlement code.
        YishuvMaamadMunitzipali (Optional[str]): Municipal status.
        ShemMoatzaa (Optional[str]): Council name.
        Ishiyut1_Mezhee (Optional[str]): Partner ID variation.
    """
    Name: Optional[str] = Field(default=None, description="שם השותף המשויך למסמך", examples=["יעקובי יעקב"])
    Mezhee: Optional[str] = Field(default=None, description="ת.ז / ח.פ בהתאם לסוג האישיות", examples=["18"])
    BirthDate: Optional[datetime] = Field(default=None, description="תאריך לידה (בשותף שהוא לא אדם השדה יהיה ריק-NULL)", examples=["2026-02-09"])
    IshiyutType: Optional[int] = Field(default=None, description="סוג האישיות (לדוגמה: אדם פרטי / חברה)", examples=[1])
    MatzavMishpachti: Optional[int] = Field(default=None, description="מצב משפחתי")
    SgiraDate: Optional[datetime] = Field(default=None, description="תאריך סגירת המכרז", examples=["2026-05-15"])
    MichrazID: int = Field(description="מספר המכרז", examples=[20250300])
    SubType: Optional[int] = Field(default=None, description="תת סוג מסמך", examples=[1])
    MatziaAttachmentTypeCode: int = Field(..., description="סוג המסמך", examples=[1])
    ShutafimIds: Optional[str] = Field(default=None, description="מזהי השותפים המשויכים למסמך בהפרדת פסיק", examples=["123456789,987654321"])
    ShutafimNames: Optional[str] = Field(default=None, description="שמות השותפים המשויכים למסמך בהפרדת פסיק", examples=["ישראל ישראלי,יעקב יעקובי"])
    FileExtension: Optional[str] = Field(default=None, description="סוג קובץ / סיומת המסמך", examples=[ ".pdf"])
    shemYeshuv: Optional[str] = Field(default=None, description="שם יישוב")
    KodYeshuv: Optional[int] = Field(default=None, description="קוד יישוב")
    YishuvMaamadMunitzipali: Optional[str] = Field(default=None, description="מעמד מוניציפלי")
    ShemMoatzaa: Optional[str] = Field(default=None, description="שם מועצה")
    Ishiyut1_Mezhee: Optional[str] = Field(default=None, alias="Ishiyut1.Mezhee", description="ת.ז בן.בת הזוג")
    Ishiyut1_Name: Optional[str] = Field(default=None, alias="Ishiyut1.Name", description="שם בן/בת הזוג")
    KhalYaad: Optional[int] = Field(default=None, description="קהל היעד אליו נרשם השותף")



class Document(BaseModel):
    """Represents a document with its metadata and content.

    Attributes:
        DocName (str): Unique identifier (GUID) of the document.
        Base64Content (Optional[Base64Bytes]): The content of the file in bytes.
        Properties (DocProperties): Metadata properties associated with the document.
    """
    model_config = ConfigDict(validate_assignment=True)

    DocName: str = Field(description="מזהה ייחודי של המסמך", examples=["2B7D3A40-8BAB-43DA-A17C-2DAC16AEFCF2"])
    Base64Content: Optional[Base64Bytes] = Field(default=None, repr=False, description="תוכן הקובץ כבייטים", examples=[b"JVBERi0xLjQKJcOkw7zDtsOfCjIgMCBvY..."])
    Properties: DocProperties

    async def get_doc_file(self, client: httpx.AsyncClient) -> None:
        """
        Fetches a specific attachment file by the document's DocName GUID
        and updates the Base64Content attribute in-place.

        Args:
            client (httpx.AsyncClient): The async HTTP client used to make the request.

        Returns:
            None
        """
        file_guid = self.DocName
        url = settings.GET_FILE_URL.format(file_guid=file_guid)
        try:
            response = await client.get(url, headers={"DocumentAI_ApiKey": settings.API_KEY})
            response.raise_for_status()

            content = response.content

            self.Base64Content = content

        except httpx.HTTPStatusError as e:
            print(f"HTTP error fetching attachment {file_guid}: {e}")
            raise DataFetchingError

        except Exception as e:
            print(f"Unexpected error fetching attachment {file_guid}: {e}")
            raise DataFetchingError

    
    async def save_file_locally(self, base_folder="downloads"):
        """Saves the current document's content to a local folder.

        Creates a subdirectory named after the `michraz_id` within the specified
        `base_folder` and writes the document content to disk.

        Args:
            base_folder (str): The root directory where attachments should be saved.
                Defaults to "downloads" in the project root.

        Returns:
            None
        """

        project_root = settings.APP_ROOT_DIR
        base_folder = project_root / base_folder

        # Create the directory for this specific michraz
        michraz_id = self.Properties.MichrazID

        folder_path = base_folder / str(michraz_id)
        folder_path.mkdir(parents=True, exist_ok=True)

        base64_content = self.Base64Content

        if not base64_content:
            print(f"No content to save for document {self.DocName}")
            return

        doc_name = self.DocName if self.DocName else "unknown_file"
        extension = self.Properties.FileExtension if self.Properties.FileExtension else ""

        file_bytes = base64_content

        file_path = folder_path / f"{doc_name}{extension}"
        try:
            file_path.write_bytes(file_bytes)
            print(f"Saved {doc_name} to {file_path}")
        except (ValueError, TypeError, binascii.Error) as e:
            print(f"Error decoding Base64 content for document {doc_name}: {e}")
        except OSError as e:
            print(f"FileSystem error saving document {doc_name} to {file_path}: {e}")
        except Exception as e:
            print(f"Unexpected error saving document {doc_name}: {e}")
