"""Sarvam Vision OCR for scanned PDFs.

This is deliberately an opt-in server feature.  It only runs when a document
has no usable selectable-text layer and ``SARVAM_VISION_ENABLED=true`` is set;
digital PDFs continue through the faster, no-extra-cost layout path.
"""

from __future__ import annotations

import asyncio
import io
import logging
import os
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any

import fitz
import requests

from app.services.layout_pdf_writer import TextBlock

logger = logging.getLogger(__name__)

VISION_LANGUAGE_CODES = {
    "english": "en-IN", "hindi": "hi-IN", "marathi": "mr-IN", "gujarati": "gu-IN",
    "tamil": "ta-IN", "telugu": "te-IN", "kannada": "kn-IN", "malayalam": "ml-IN",
    "bengali": "bn-IN", "punjabi": "pa-IN", "en": "en-IN", "hi": "hi-IN",
    "mr": "mr-IN", "gu": "gu-IN", "ta": "ta-IN", "te": "te-IN",
}
TERMINAL_STATES = {"completed", "partially_completed", "failed", "rejected"}


def _schema_summary(value: Any, depth: int = 0) -> Any:
    """Log response shape only, never document text or user content."""
    value = _plain(value)
    if depth >= 3:
        return type(value).__name__
    if isinstance(value, dict):
        return {str(key): _schema_summary(item, depth + 1) for key, item in value.items()}
    if isinstance(value, list):
        return {"list_length": len(value), "item": _schema_summary(value[0], depth + 1) if value else None}
    return type(value).__name__


def is_sarvam_vision_enabled() -> bool:
    return os.getenv("SARVAM_VISION_ENABLED", "false").lower() in {"1", "true", "yes"}


def _document_parse_method(doc_ai: Any):
    """Return Sarvam's current full-document OCR operation.

    ``parse`` is the supported Document AI operation. ``digitise`` is kept
    only for older SDKs already deployed in existing environments.
    """
    return getattr(doc_ai, "parse", None) or getattr(doc_ai, "digitise", None)


def _value(value: Any, name: str, default: Any = None) -> Any:
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


def _plain(value: Any) -> Any:
    """Convert SDK response models to ordinary JSON-compatible objects."""
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if hasattr(value, "to_dict"):
        return value.to_dict()
    return value


def _bbox_to_rect(bbox: Any, page: fitz.Page, source_width: float, source_height: float) -> tuple[float, float, float, float] | None:
    """Turn Vision JSON bounding-box variants into PDF points."""
    if isinstance(bbox, dict):
        if "x2" in bbox or "y2" in bbox:
            left, top, right, bottom = bbox.get("x1"), bbox.get("y1"), bbox.get("x2"), bbox.get("y2")
        else:
            left = bbox.get("x", bbox.get("left", bbox.get("x0")))
            top = bbox.get("y", bbox.get("top", bbox.get("y0")))
            right = bbox.get("right", bbox.get("x1"))
            bottom = bbox.get("bottom", bbox.get("y1"))
        if right is None and left is not None:
            right = left + bbox.get("width", 0)
        if bottom is None and top is not None:
            bottom = top + bbox.get("height", 0)
    elif isinstance(bbox, (list, tuple)) and len(bbox) >= 4:
        left, top, right, bottom = bbox[:4]
    else:
        return None
    try:
        left, top, right, bottom = map(float, (left, top, right, bottom))
    except (TypeError, ValueError):
        return None
    if right <= left or bottom <= top:
        return None
    # Document AI returns page dimensions alongside JSON blocks. Scaling also
    # works for pixels and avoids assuming A4 on uploaded documents. Some
    # Document AI responses report a portrait canvas for a landscape PDF;
    # applying those boxes directly rotates every replacement lane. Detect
    # that 90-degree orientation mismatch and map the box back to the PDF.
    page_is_landscape = page.rect.width > page.rect.height
    source_is_landscape = source_width > source_height
    if page_is_landscape != source_is_landscape:
        nx0, ny0 = left / source_width, top / source_height
        nx1, ny1 = right / source_width, bottom / source_height
        return (
            (1 - ny1) * page.rect.width,
            nx0 * page.rect.height,
            (1 - ny0) * page.rect.width,
            nx1 * page.rect.height,
        )
    scale_x = page.rect.width / source_width if source_width else 1
    scale_y = page.rect.height / source_height if source_height else 1
    return (left * scale_x, top * scale_y, right * scale_x, bottom * scale_y)


def _blocks_from_metadata(metadata: dict[str, Any], page: fitz.Page, page_number: int) -> list[TextBlock]:
    # Document AI JSON has used both a direct page object and a result/page
    # wrapper across SDK releases. Normalise both before reading blocks.
    metadata = metadata.get("page", metadata.get("result", metadata))
    dimensions = metadata.get("dimensions", {})
    width = float(
        metadata.get("width") or metadata.get("image_width") or dimensions.get("width") or page.rect.width
    )
    height = float(
        metadata.get("height") or metadata.get("image_height") or dimensions.get("height") or page.rect.height
    )
    block_container = metadata.get("layout", metadata)
    result: list[TextBlock] = []
    for item in block_container.get("blocks", []):
        text = str(item.get("text") or "").strip()
        layout_tag = str(item.get("layout_tag") or item.get("type") or "").lower()
        # Vision can return a generated description for large photographic
        # regions. Preserve original photos/artwork rather than translating
        # that description onto the image.
        visual_description_prefixes = (
            "this image", "the image", "there is no text", "image shows", "the picture",
        )
        if layout_tag in {"image", "figure", "illustration", "picture", "logo", "stamp", "signature", "seal"} or text.lower().startswith(visual_description_prefixes):
            continue
        rect = _bbox_to_rect(
            item.get("coordinates", item.get("bbox")), page, width, height
        )
        if not rect and item.get("bbox_norm"):
            normalized = item["bbox_norm"]
            if len(normalized) == 4:
                rect = tuple(float(value) * dimension for value, dimension in zip(
                    normalized, (page.rect.width, page.rect.height) * 2
                ))
        if not text or not rect:
            continue
        bounds = fitz.Rect(rect) & page.rect
        if bounds.is_empty or bounds.get_area() > page.rect.get_area() * 0.85:
            continue
        rect = tuple(bounds)
        rect_height = bounds.height
        # A paragraph's total height is not its font size. Estimate text
        # size from glyph area, preserving larger headings on scanned pages.
        em = (bounds.get_area() / max(1, len(text)) / 0.65) ** 0.5
        result.append(TextBlock(
            page_number=page_number,
            rect=rect,
            text=text,
            font_size=max(8.0, min(page.rect.width * 0.065, rect_height * 0.9, em)),
            color=(0, 0, 0),
            is_bold=layout_tag in {"title", "heading", "header", "section-title"},
        ))
    return result


def _page_payloads(payload: Any) -> list[dict[str, Any]]:
    """Find Document AI page JSON in SDK responses or downloaded metadata."""
    payload = _plain(payload)
    if not isinstance(payload, dict):
        return []
    if isinstance(payload.get("documents"), list):
        return [page for doc in payload["documents"] for page in _page_payloads(doc)]
    if isinstance(payload.get("pages"), list):
        return [page for page in payload["pages"] if isinstance(page, dict)]
    if isinstance(payload.get("result"), dict):
        return _page_payloads(payload["result"])
    if isinstance(payload.get("page"), dict):
        return [payload]
    if isinstance(payload.get("blocks"), list) or isinstance(payload.get("layout"), dict):
        return [payload]
    return []


def _vision_blocks_sync(pdf_path: str, source_language: str, max_pages: int | None) -> list[TextBlock]:
    """Submit at most ten pages per Vision job and return positioned blocks."""
    if not is_sarvam_vision_enabled() or not os.getenv("SARVAM_API_KEY"):
        return []
    try:
        from sarvamai import SarvamAI
    except ImportError:
        logger.error("Sarvam Vision is enabled but the sarvamai package is missing")
        return []

    document = fitz.open(pdf_path)
    try:
        requested_pages = min(document.page_count, max_pages) if max_pages else document.page_count
        client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"], timeout=90.0)
        all_blocks: list[TextBlock] = []
        language = VISION_LANGUAGE_CODES.get(source_language.lower(), "en-IN")
        for start in range(0, requested_pages, 10):
            end = min(start + 10, requested_pages)
            partial = fitz.open()
            partial.insert_pdf(document, from_page=start, to_page=end - 1)
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as temp:
                temp_path = temp.name
                partial.save(temp_path, garbage=4, deflate=True)
            partial.close()
            try:
                with open(temp_path, "rb") as pdf_file:
                    # Sarvam renamed the full-document OCR operation from
                    # ``digitise`` to Document AI ``parse``. Prefer the
                    # current API (which preserves reading order, layout and
                    # tables) and keep the legacy method as a compatibility
                    # fallback for older SDK deployments.
                    parse_method = _document_parse_method(client.doc_ai)
                    if parse_method is None:
                        raise RuntimeError("Sarvam Document AI parse operation is unavailable")
                    job = parse_method(
                        file=[(Path(pdf_path).name, pdf_file, "application/pdf")],
                        language=language,
                    )
                job_id = _value(job, "job_id")
                deadline = time.monotonic() + 180
                while time.monotonic() < deadline:
                    status = client.doc_ai.get_status(job_id=job_id)
                    state = str(_value(status, "status", "")).lower()
                    if state in TERMINAL_STATES:
                        break
                    time.sleep(3)
                if state not in {"completed", "partially_completed"}:
                    logger.warning("Sarvam Vision job %s ended as %s", job_id, state)
                    continue
                # The SDK's tagged union rejects current digitise responses.
                # Read the documented JSON envelope and keep ZIP compatibility.
                payloads: list[dict[str, Any]] = []
                try:
                    result = requests.get(
                        f"https://api.sarvam.ai/doc-ai/v1/job/{job_id}/results",
                        headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]},
                        timeout=12, allow_redirects=False,
                    )
                    result.raise_for_status()
                    result_response = result.json()
                    logger.info("Sarvam Vision results schema for %s: %s", job_id, _schema_summary(result_response))
                    payloads = [p for p in _page_payloads(result_response) if p.get("blocks")]
                except Exception as results_error:
                    logger.info("Sarvam Vision results endpoint unavailable for %s: %s", job_id, results_error)
                if not payloads:
                    download = client.doc_ai.get_download_url(job_id=job_id)
                    response = requests.get(_value(download, "url"), timeout=60)
                    response.raise_for_status()
                    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
                        # Managed Document AI currently bundles the structured
                        # result as `<uploaded-file>.json` at the ZIP root,
                        # while other releases use `metadata/page_*.json`.
                        # Parse every result JSON (never the manifest) and
                        # normalise its `result.pages` payload below.
                        metadata_names = sorted(
                            name for name in archive.namelist()
                            if name.endswith(".json") and not name.rsplit("/", 1)[-1] == "manifest.json"
                        )
                        import json
                        for name in metadata_names:
                            archive_payload = json.loads(archive.read(name))
                            logger.info("Sarvam Vision ZIP schema for %s/%s: %s", job_id, name, _schema_summary(archive_payload))
                            payloads.extend(_page_payloads(archive_payload))
                        if not payloads:
                            logger.warning("Sarvam Vision returned no page metadata for job %s (files: %s)", job_id, archive.namelist())
                batch_blocks = []
                for offset, metadata in enumerate(payloads):
                    page_index = start + int(metadata.get("page_num") or offset + 1) - 1
                    if start <= page_index < end:
                        batch_blocks.extend(_blocks_from_metadata(metadata, document[page_index], page_index))
                logger.info(
                    "Sarvam Vision parse job %s produced %s positioned blocks for pages %s-%s",
                    job_id, len(batch_blocks), start + 1, end,
                )
                all_blocks.extend(batch_blocks)
            except Exception as exc:
                logger.warning("Sarvam Vision OCR failed for pages %s-%s: %s", start + 1, end, exc)
            finally:
                os.unlink(temp_path)
        return all_blocks
    finally:
        document.close()


async def extract_sarvam_vision_blocks(
    pdf_path: str, source_language: str, max_pages: int | None = None
) -> list[TextBlock]:
    """Non-blocking async wrapper for Sarvam Vision's asynchronous job API."""
    return await asyncio.to_thread(_vision_blocks_sync, pdf_path, source_language, max_pages)
