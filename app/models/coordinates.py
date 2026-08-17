from pydantic import BaseModel, Field


class DocumentTypeNotSupported(Exception):
    """Exception raised when the document type is not supported."""

    pass


class DocumentParsingError(Exception):
    """Exception raised when there is an error parsing the document."""

    pass


class Coordinates(BaseModel):
    """Represents the bounding box coordinates of each document.

    Attributes:
        xmin (int): The x-coordinate of the minimum boundary.
        xmax (int): The x-coordinate of the maximum boundary.
        ymin (int): The y-coordinate of the minimum boundary.
        ymax (int): The y-coordinate of the maximum boundary.
    """

    xmin: int = Field(description="Normalized X-coordinate of the left boundary (0 = left, 1000 = right)")
    xmax: int = Field(description="Normalized X-coordinate of the right boundary (0 = left, 1000 = right)")
    ymin: int = Field(description="Normalized Y-coordinate of the top boundary (0 = top, 1000 = bottom)")
    ymax: int = Field(description="Normalized Y-coordinate of the bottom boundary (0 = top, 1000 = bottom)")
    Rotation: int = Field(default=0, description="The rotation of the document in the image")


class CoordinatesList(BaseModel):
    """A dict of bounding box coordinates for multiple images - mapping image order to a list of bounding boxes of the documents.
    index corresponds to image order - starts from 0.
    coordinates corresponds to a list of documents within the same image.
    Attributes:
        CoordList (dict[int, list[Coordinates]]): Dict of list of Coordinates objects.
    """

    CoordList: dict[int, list[Coordinates]] | None = Field(default=None, description="Mapping of image index (starting from 0) to a list of bounding boxes of the documents within that image")
