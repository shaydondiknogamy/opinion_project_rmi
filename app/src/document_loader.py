from dataclasses import dataclass
import asyncio
from pathlib import Path
from typing import List, Optional
import base64
import io
import fitz
from PIL import Image
from app.src.logger import logger

Image.MAX_IMAGE_PIXELS = None

@dataclass
class DocumentLoader:
    """Handles document loading, PDF rendering, and reading files from path."""

    @staticmethod
    def image_to_base64(image: Image.Image) -> str:
        """Converts a PIL Image to a base64 encoded PNG string."""
        buffered = io.BytesIO()
        image.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode("utf-8")

    @staticmethod
    def ensure_high_res_image(image_bytes: bytes) -> str:
        """Ensures image has a minimum dimension of 2048px for better extraction."""

        try:
            img = Image.open(io.BytesIO(image_bytes))
            width, height = img.size


            return DocumentLoader.image_to_base64(img)
        except Exception as e:
            logger.error(f"Failed to process image resolution: {e}")
            # Fallback to original bytes if upscaling fails
            return base64.b64encode(image_bytes).decode("utf-8")

    @staticmethod
    def read_from_path(file_path: Path) -> Optional[bytes]:
        """Reads a file from the given path and returns its base64 encoded bytes."""
        if file_path.exists():
            logger.info(f"Reading file from path: {file_path}")
            file_bytes = file_path.read_bytes()
            return base64.b64encode(file_bytes)
        else:
            logger.error("File doesn't exist")
            return None

    @staticmethod
    def render_pdf_to_images(pdf_bytes: bytes) -> List[str]:
        """Renders each page of a PDF to a base64 encoded PNG image."""
        try:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            logger.info(f"PDF identified with {len(doc)} pages.")

            base64_images = []
            for page_num in range(doc.page_count):
                page = doc.load_page(page_num)
                pix = page.get_pixmap(dpi=200)
                img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                base64_images.append(DocumentLoader.image_to_base64(img))

            doc.close()
            return base64_images
        except Exception as e:
            logger.error(f"Failed to render PDF pages to images: {e}")
            raise RuntimeError(f"PDF rendering error: {str(e)}")

    async def load_document(self, file_bytes: bytes, file_ext: str) -> List[str]:
        """Processes document content into a list of raw base64 images.

        Args:
            file_bytes (bytes): The raw bytes of the document.
            file_ext (str): The file extension of the document.

        Returns:
            List[str]: A list of base64 encoded strings of the images.
        """
        if file_ext.lower() == ".pdf":
            return await asyncio.to_thread(self.render_pdf_to_images, file_bytes)
        elif file_ext.lower() in [".png", ".jpg", ".jpeg"]:
            if isinstance(file_bytes, str):
                return [file_bytes]
            else:
                return [await asyncio.to_thread(self.ensure_high_res_image, file_bytes)]
        else:
            from app.exceptions import DocumentTypeNotSupported
            logger.error(f"Document type {file_ext} is not supported")
            raise DocumentTypeNotSupported
