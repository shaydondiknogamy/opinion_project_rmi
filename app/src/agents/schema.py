from pydantic import BaseModel, Field
from typing import List
from dataclasses import dataclass

class PreparationOutput(BaseModel):
    image_indices: List[int] = Field(
        description="Indices of the isolated, upright documents ready to be read. "
                    "Exclude pages you cropped from and images you rotated; include "
                    "the newest version of each document. No duplicates."
    )


@dataclass
class ExtractionDeps:
    active_images: List[bytes]

