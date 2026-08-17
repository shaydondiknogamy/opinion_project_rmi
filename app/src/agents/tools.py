import io
import asyncio
from typing import List
from PIL import Image, ImageOps
from pydantic_ai import RunContext, BinaryContent
from .schema import ExtractionDeps
from app.src.logger import logger


def _load_image(raw_bytes: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(raw_bytes))
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    return img

def _dump_image(img: Image.Image) -> bytes:
    buffered = io.BytesIO()
    img = ImageOps.exif_transpose(img)

    if img.mode != "RGB":
        img = img.convert("RGB")
    img.save(buffered, format="PNG")
    return buffered.getvalue()


async def crop_document(ctx: RunContext[ExtractionDeps], image_index: int, coords: List[int]) -> BinaryContent:
    """
    Isolates one inner document from the image it was scanned or photographed inside.

    Use this to separate a document from its background: a תעודת זהות, a ספח, a דרכון,
    a certificate or form lying on a desk, a card resting on other papers. Call it once
    per document. If one image holds an ID card and its ספח side by side, that is two
    separate calls.

    Box the document WHOLE — all four edges including its printed border, with roughly
    5% margin so no printed character sits on the crop edge. Do NOT crop a fragment, a
    single field, a table, a paragraph, or one half of a card. Do NOT crop an image that
    already contains exactly one document filling the frame; use it as it is.

    Orientation does not matter here. A sideways card is cropped by its own bounding box
    and straightened afterwards with rotate_document.

    Args:
        ctx: The runtime context (automatically handled, do not pass explicitly).
        image_index: The 0-based index of the target image to crop.
        coords: A list of 4 integers [ymin, xmin, ymax, xmax], normalised to a strict
                0-1000 scale where 0 is top/left and 1000 is bottom/right. Values
                outside that range are clamped.

    Returns:
        BinaryContent: The cropped image data.

    Side Effects:
        The crop is appended to the end of the active images list. To operate on it
        further, use its new index (the latest/highest index), not the index of the
        page it came from.
    """
    if not 0 <= image_index < len(ctx.deps.active_images):
        raise ValueError(f"Invalid image_index: {image_index}. Valid indices are 0 to {len(ctx.deps.active_images) - 1}.")

    if len(coords) != 4:
        raise ValueError(f"coords must hold exactly 4 integers [ymin, xmin, ymax, xmax], got {len(coords)}.")

    def _process_crop():
        try:
            raw_bytes = ctx.deps.active_images[image_index]
            img = _load_image(raw_bytes)
            width, height = img.size

            # Clamp rather than rescale. A single out-of-range value must not shift the
            # other three, which is what inferring an alternate scale would do.
            ymin_r, xmin_r, ymax_r, xmax_r = [max(0, min(1000, int(c))) for c in coords]
            scale = 1000.0

            xmin = int((xmin_r / scale) * width)
            ymin = int((ymin_r / scale) * height)
            xmax = int((xmax_r / scale) * width)
            ymax = int((ymax_r / scale) * height)

            left, right = min(xmin, xmax), max(xmin, xmax)
            top, bottom = min(ymin, ymax), max(ymin, ymax)

            if right - left < 2 or bottom - top < 2:
                raise ValueError(f"Degenerate crop box {coords} — the region has no area. Widen it and try again.")

            cropped_img = img.crop((left, top, right, bottom))
            return _dump_image(cropped_img)
        except Exception as e:
            logger.error(f"Crop operation failed: {e}")
            raise e

    updated_bytes = await asyncio.to_thread(_process_crop)

    # Append the processed image to the state so future operations can use it
    ctx.deps.active_images.append(updated_bytes)

    # Returning BinaryContent lets the LLM visually inspect its crop in the next turn
    return BinaryContent(data=updated_bytes, media_type="image/png")

async def rotate_document(ctx: RunContext[ExtractionDeps], image_index: int, rotate_degrees_clockwise: int) -> BinaryContent:
    """
    Rotates an image in quarter turns to correct gross orientation.

    Pass the rotation needed to bring the document upright, measured CLOCKWISE. The tool
    applies exactly the angle you give it; it does not work out the orientation for you.
    Find where the TOP of the document currently sits:

        top is against the LEFT edge             ->   90
        top is at the BOTTOM (upside down)       ->  180
        top is against the RIGHT edge            ->  270
        top is already at the top                ->  do not call this tool

    On a תעודת זהות or דרכון the top is the edge carrying the printed header
    (מדינת ישראל / תעודת זהות), with the photo below it.

    These documents are in Hebrew, which reads right-to-left. Do NOT infer orientation
    from the direction the text runs — a correctly oriented Hebrew document reads
    right-to-left and that says nothing about which way is up. Use the header and photo.

    This tool cannot correct a tilt of a few degrees, and it does not make small text
    more readable.

    Args:
        ctx: The runtime context (automatically handled, do not pass explicitly).
        image_index: The 0-based index of the target image to rotate.
        rotate_degrees_clockwise: Strictly one of 90, 180, 270.

    Returns:
        BinaryContent: The rotated image data as a PNG.

    Side Effects:
        The result is appended to the end of the active images list; use its new index
        for anything further. Rotating by 90 or 270 swaps the image's width and height,
        so any 0-1000 coordinates worked out against the original no longer map to the
        same region in the result.

    Raises:
        ValueError: If image_index is invalid or the angle is not 90, 180, or 270.
    """
    if not 0 <= image_index < len(ctx.deps.active_images):
        raise ValueError(f"Invalid image_index: {image_index}. Valid indices are 0 to {len(ctx.deps.active_images) - 1}.")

    # Enforce strict validation so the agent can self-correct if it hallucinates an angle
    if rotate_degrees_clockwise not in (90, 180, 270):
        raise ValueError(f"Unsupported rotation angle: {rotate_degrees_clockwise}°. Tool only supports 90, 180, or 270 degrees.")

    def _process_rotate():
        try:
            raw_bytes = ctx.deps.active_images[image_index]
            img = _load_image(raw_bytes)

            # PIL's Transpose constants are COUNTER-clockwise, so the clockwise angle the
            # caller passes maps to its complement: 90 CW -> ROTATE_270, 270 CW ->
            # ROTATE_90. 180 is symmetric. transpose() handles quarter turns without loss.
            if rotate_degrees_clockwise == 90:
                rotated_img = img.transpose(Image.Transpose.ROTATE_270)
            elif rotate_degrees_clockwise == 180:
                rotated_img = img.transpose(Image.Transpose.ROTATE_180)
            else:  # 270
                rotated_img = img.transpose(Image.Transpose.ROTATE_90)

            return _dump_image(rotated_img)
        except Exception as e:
            logger.error(f"Rotation operation failed: {e}")
            raise e

    updated_bytes = await asyncio.to_thread(_process_rotate)
    ctx.deps.active_images.append(updated_bytes)

    return BinaryContent(data=updated_bytes, media_type="image/png")

async def view_image(ctx: RunContext[ExtractionDeps], image_index: int) -> BinaryContent:
    """
    Brings one image from the active images list into view so its content can be read.

    Use this to look at a document before extracting fields from it: a תעודת זהות, a
    ספח, a דרכון. Call it once per document you need to read, then read every field you
    need from that document while it is in view.

    The images have already been prepared — separated from their background and turned
    upright — before this agent runs. Preparation appends its results to the end of the
    list, so for a given document the prepared version sits at a HIGHER index than the
    original page it came from. Read the prepared version. The earlier indices are the
    raw scans and are kept only for lineage.

    This tool is inert. It does not crop, rotate, zoom, sharpen, upscale or re-render.
    Viewing the same index twice returns exactly the same pixels. If a field is illegible
    at first view it will be illegible at every later view — record it as unreadable and
    move on rather than calling this tool again on the same index.

    Args:
        ctx: The runtime context (automatically handled, do not pass explicitly).
        image_index: The 0-based index of the image to view.

    Returns:
        BinaryContent: The image data as PNG, for visual inspection in the next turn.

    Side Effects:
        None. Nothing is appended, replaced or reordered, and indices stay stable.

    Raises:
        ValueError: If image_index is outside the range of the active images list.
    """
    if not 0 <= image_index < len(ctx.deps.active_images):
        raise ValueError(f"Invalid image_index: {image_index}. Valid indices are 0 to {len(ctx.deps.active_images) - 1}.")
    return BinaryContent(data=ctx.deps.active_images[image_index], media_type="image/png")
