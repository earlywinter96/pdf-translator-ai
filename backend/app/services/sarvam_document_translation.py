"""Sarvam Document Translation integration.

The Document Translation API is the high-fidelity path for whole PDF output:
Sarvam parses the document, translates it, and renders the translated PDF
while retaining the source layout.  The existing local layout writer remains
the fallback when this optional provider is disabled or unavailable.
"""

from __future__ import annotations

import logging
import os
import re
import time
from pathlib import Path
from typing import Any

import fitz
import requests

logger = logging.getLogger(__name__)

API_BASE = os.getenv("SARVAM_API_BASE", "https://api.sarvam.ai").rstrip("/")
LANGUAGE_CODES = {
    "english": "en-IN", "en": "en-IN", "hindi": "hi-IN", "hi": "hi-IN",
    "marathi": "mr-IN", "mr": "mr-IN", "gujarati": "gu-IN", "gu": "gu-IN",
    "tamil": "ta-IN", "ta": "ta-IN", "telugu": "te-IN", "te": "te-IN",
    "kannada": "kn-IN", "kn": "kn-IN", "malayalam": "ml-IN", "ml": "ml-IN",
    "bengali": "bn-IN", "bn": "bn-IN", "punjabi": "pa-IN", "pa": "pa-IN",
    "odia": "or-IN", "or": "or-IN", "assamese": "as-IN", "as": "as-IN",
    "nepali": "ne-IN", "ne": "ne-IN", "sanskrit": "sa-IN", "sa": "sa-IN",
    "urdu": "ur-IN", "ur": "ur-IN", "kashmiri": "ks-IN", "ks": "ks-IN",
    "konkani": "kok-IN", "kok": "kok-IN", "maithili": "mai-IN", "mai": "mai-IN",
}

LEGAL_MARKERS = re.compile(
    r"\b(government|department|court|judicial|act|section|notice|registrar|"
    r"affidavit|petition|order|cooperative|society|legal|hereby|whereas)\b",
    re.IGNORECASE,
)
LEGAL_MARKERS_INDIAN = re.compile(
    r"(शासन|सरकार|न्यायालय|अधिनियम|कलम|सूचना|नोंदणी|आदेश|शपथपत्र|"
    r"सरकारी|कायदा|न्यायिक|સરકાર|અધિનિયમ|નોટિસ|આદેશ|કાયદો)",
)


def is_document_translation_enabled() -> bool:
    """Whether the high-fidelity Sarvam PDF provider is enabled."""
    return (
        os.getenv("SARVAM_DOCUMENT_TRANSLATION_ENABLED", "false").lower()
        in {"1", "true", "yes", "on"}
        and bool(os.getenv("SARVAM_API_KEY", "").strip())
    )


def language_code(language: str) -> str:
    return LANGUAGE_CODES.get(str(language or "").strip().lower(), str(language).strip())


def detect_document_genre(pdf_path: str, source_language: str) -> str:
    """Return Sarvam's genre enum for official/legal documents.

    This is intentionally conservative.  The full text is never sent to logs;
    only a short local sample is inspected to choose the provider prompt.
    """
    configured = os.getenv("SARVAM_DOCUMENT_GENRE", "").strip().upper()
    if configured in {"NON_FICTION", "ADULT_FICTION", "CHILDREN_FICTION", "RELIGIOUS", "LEGAL", "ACADEMIC"}:
        return configured
    try:
        with fitz.open(pdf_path) as document:
            sample = "\n".join(page.get_text() for page in document[:3])[:12000]
    except Exception:
        sample = ""
    filename = Path(pdf_path).name
    if LEGAL_MARKERS.search(sample) or LEGAL_MARKERS_INDIAN.search(sample) or LEGAL_MARKERS.search(filename):
        return "LEGAL"
    return "NON_FICTION"


def create_page_subset(pdf_path: str, page_limit: int | None) -> tuple[str, bool]:
    """Create a temporary PDF containing the purchased/preview page range."""
    if page_limit is None:
        return pdf_path, False
    with fitz.open(pdf_path) as source:
        if page_limit >= source.page_count:
            return pdf_path, False
        subset = fitz.open()
        subset.insert_pdf(source, from_page=0, to_page=max(0, page_limit - 1))
        temp_path = f"{pdf_path}.sarvam-{page_limit}.pdf"
        subset.save(temp_path, garbage=4, deflate=True)
        subset.close()
    return temp_path, True


def _page_ink_ratio(page: fitz.Page) -> float:
    """Estimate visible page coverage without relying on extractable text.

    Many Indian PDFs contain outlined glyphs or rasterized text, so a text
    length check alone cannot detect an export that silently dropped content.
    A small grayscale render gives us a cheap, renderer-independent signal.
    """
    pixmap = page.get_pixmap(matrix=fitz.Matrix(0.2, 0.2), colorspace=fitz.csGRAY, alpha=False)
    samples = pixmap.samples
    if not samples:
        return 0.0
    # Ignore near-white paper; count anti-aliased text, lines, and artwork.
    return sum(1 for value in samples if value < 245) / len(samples)


def validate_rendered_output(source_path: str, output_path: str) -> None:
    """Reject provider PDFs that lost most visible source content.

    Sarvam can return a technically valid PDF with the page count intact but
    with vector/raster text missing.  Falling back is safer than presenting a
    blank or partial translation to a paying customer.
    """
    with fitz.open(source_path) as source, fitz.open(output_path) as output:
        if output.page_count != source.page_count:
            raise RuntimeError(
                f"translated PDF page count mismatch: expected {source.page_count}, got {output.page_count}"
            )
        for index, (source_page, output_page) in enumerate(zip(source, output), start=1):
            source_ratio = _page_ink_ratio(source_page)
            output_ratio = _page_ink_ratio(output_page)
            # Blank/near-blank source pages are valid. For content-bearing
            # pages, the export must retain a meaningful fraction of visible
            # ink even when translated line wrapping changes.
            if source_ratio >= 0.001 and output_ratio < source_ratio * 0.25:
                raise RuntimeError(
                    f"translated PDF page {index} lost visible content "
                    f"(source coverage={source_ratio:.3f}, output={output_ratio:.3f})"
                )


def _headers(api_key: str) -> dict[str, str]:
    return {"api-subscription-key": api_key, "Content-Type": "application/json"}


def _request(response: requests.Response, operation: str) -> dict[str, Any]:
    if not response.ok:
        detail = response.text[:500]
        raise RuntimeError(
            f"Sarvam {operation} failed ({response.status_code}): {detail}"
        )
    return response.json() if response.content else {}


def _translation_state(payload: dict[str, Any], target: str) -> str:
    for item in payload.get("translations", []) or []:
        if item.get("target_language_code") == target:
            return str(item.get("state", "")).lower()
    return str(payload.get("job_state", "")).lower()


def translate_pdf_sync(
    pdf_path: str,
    output_path: str,
    source_language: str,
    target_language: str,
    style: str | None = None,
) -> dict[str, Any]:
    """Translate one PDF with Sarvam Document Translation and download it."""
    api_key = os.getenv("SARVAM_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("SARVAM_API_KEY is not configured")
    source = language_code(source_language)
    target = language_code(target_language)
    genre = detect_document_genre(pdf_path, source_language)
    requested_style = str(style or "").strip().lower()
    style_guidelines = os.getenv("SARVAM_DOCUMENT_STYLE_GUIDELINES", "").strip()
    # Keep the style choice in the provider request.  These instructions are
    # deliberately lightweight: they improve register and preservation
    # without adding a second Document AI job for ordinary PDFs.
    if requested_style == "formal" or genre == "LEGAL":
        genre = "LEGAL" if genre == "LEGAL" else "NON_FICTION"
        style_guidelines = (
            "Translate in a formal, precise, official register. Preserve names, "
            "dates, reference numbers, headings, seals, tables, and legal terms. "
            "Do not summarize, omit, or invent content. Preserve the source layout."
            + (f" {style_guidelines}" if style_guidelines else "")
        )
    elif requested_style == "general":
        style_guidelines = (
            "Translate clearly for students and general readers. Preserve every "
            "heading, paragraph, list, table, equation, note, page number, and "
            "diagram label. Do not summarize, omit, or invent content. Preserve "
            "the source layout and readable text size."
            + (f" {style_guidelines}" if style_guidelines else "")
        )
    elif requested_style == "casual":
        style_guidelines = (
            "Use natural, easy-to-read language suitable for informal books and "
            "personal notes. Preserve the complete meaning, headings, lists, "
            "tables, page structure, and all visible labels. Do not summarize or "
            "omit content, and preserve the source layout."
            + (f" {style_guidelines}" if style_guidelines else "")
        )
    payload: dict[str, Any] = {
        "job_name": Path(pdf_path).stem[:255],
        "source_language_code": source,
        "target_language_codes": [target],
        "original_filename": Path(pdf_path).name,
        "genre": genre,
        "use_native_numerals": False,
    }
    if style_guidelines:
        payload["style_guidelines"] = style_guidelines[:4000]

    session = requests.Session()
    headers = _headers(api_key)
    timeout = float(os.getenv("SARVAM_DOCUMENT_HTTP_TIMEOUT", "120"))
    job = _request(
        session.post(f"{API_BASE}/translate/document/jobs", headers=headers, json=payload, timeout=timeout),
        "job creation",
    )
    job_id = job.get("job_id")
    upload_url = job.get("upload_url")
    if not job_id or not upload_url:
        raise RuntimeError("Sarvam job creation returned no upload URL")
    with open(pdf_path, "rb") as document:
        upload = session.put(
            upload_url,
            data=document,
            headers={"Content-Type": "application/pdf", "x-ms-blob-type": "BlockBlob"},
            timeout=timeout,
        )
    if not upload.ok:
        raise RuntimeError(f"Sarvam document upload failed ({upload.status_code}): {upload.text[:300]}")
    _request(
        session.post(f"{API_BASE}/translate/document/jobs/{job_id}/start", headers=headers, timeout=timeout),
        "job start",
    )

    poll_seconds = max(2.0, float(os.getenv("SARVAM_DOCUMENT_POLL_SECONDS", "2")))
    deadline = time.monotonic() + float(os.getenv("SARVAM_DOCUMENT_TIMEOUT_SECONDS", "3600"))
    status: dict[str, Any] = {}
    while time.monotonic() < deadline:
        status = _request(
            session.get(f"{API_BASE}/translate/document/jobs/{job_id}/live-status", headers=headers, timeout=timeout),
            "job status",
        )
        state = _translation_state(status, target)
        if state in {"completed", "complete", "partiallycompleted", "partially_completed", "failed", "rejected"}:
            if state in {"failed", "rejected"}:
                raise RuntimeError(f"Sarvam document translation ended as {state}")
            break
        time.sleep(poll_seconds)
    else:
        raise TimeoutError(f"Sarvam document translation timed out after {int(deadline)} seconds")

    export_url = f"{API_BASE}/translate/document/jobs/{job_id}/export"
    export_response = session.post(
        export_url,
        params={"lang": target, "format": "pdf", "fit_line_height": "true", "fit_font_shrink": "true"},
        headers=headers,
        timeout=timeout,
    )
    export = _request(export_response, "PDF export")
    # Scope status to this export. Unscoped requests return HTTP 400.
    selector = {"export_id": export["export_id"]} if export.get("export_id") else {"lang": target}
    export_deadline = time.monotonic() + float(os.getenv("SARVAM_DOCUMENT_EXPORT_TIMEOUT_SECONDS", "900"))
    while time.monotonic() < export_deadline:
        export = _request(
            session.get(f"{API_BASE}/translate/document/jobs/{job_id}/export/status", params=selector, headers=headers, timeout=timeout),
            "export status",
        )
        export_state = str(export.get("export_state", "")).lower()
        if export_state in {"completed", "failed"}:
            break
        time.sleep(poll_seconds)
    if str(export.get("export_state", "")).lower() != "completed" or not export.get("download_url"):
        raise RuntimeError(export.get("error_message") or "Sarvam PDF export did not complete")
    download = session.get(export["download_url"], timeout=timeout)
    if not download.ok or not download.content.startswith(b"%PDF"):
        raise RuntimeError(f"Sarvam PDF download failed ({download.status_code})")
    Path(output_path).write_bytes(download.content)
    return {"provider": "sarvam_document_translation", "job_id": job_id, "genre": genre, "target": target}
