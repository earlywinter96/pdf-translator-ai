"""Layout-preserving PDF writer.

For text-based PDFs, PyMuPDF gives us the location of every selectable text
block.  We retain the source page as the canvas, remove only those text
objects, and insert Sarvam's translation into the same rectangles.  Images,
backgrounds, lines, tables, and other page artwork therefore stay intact.
"""

from __future__ import annotations

import logging
import os
import re
from html import escape, unescape
from dataclasses import dataclass
from typing import Iterable, List

import fitz
import pytesseract
from pdf2image import convert_from_path

from app.services.pdf_writer import FONTS_DIR, get_language_config
from app.services.pdf_reader import TESSERACT_LANG_MAP, prepare_image_for_ocr

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TextBlock:
    """A selectable text block and the visual information needed to replace it."""

    page_number: int
    rect: tuple[float, float, float, float]
    text: str
    font_size: float
    color: tuple[float, float, float]
    is_bold: bool


def coalesce_ocr_blocks(blocks: List[TextBlock], max_chars: int = 700) -> List[TextBlock]:
    """Merge OCR words that share a visual line.

    Vision/Tesseract can return one block per word or short line. Translating
    those spans individually is extremely slow and produces poor context. We
    merge only adjacent spans on the same page with aligned/overlapping lanes;
    the union rectangle keeps the translated paragraph in the original area.
    """
    result: List[TextBlock] = []
    current: TextBlock | None = None
    for block in blocks:
        text = re.sub(r"[\u200b-\u200f\ufeff]", "", block.text).strip()
        if not text:
            continue
        if current is None:
            current = block
            continue
        x0, y0, x1, y1 = current.rect
        bx0, by0, bx1, by1 = block.rect
        vertical_overlap = max(0.0, min(y1, by1) - max(y0, by0))
        same_line = vertical_overlap >= 0.55 * max(1, y1 - y0, by1 - by0)
        overlap = max(0.0, min(x1, bx1) - max(x0, bx0))
        min_width = max(1.0, min(x1 - x0, bx1 - bx0))
        horizontal_gap = max(0.0, max(x0, bx0) - min(x1, bx1))
        aligned = (
            overlap / min_width >= 0.15
            or abs(x0 - bx0) <= 8
            or horizontal_gap <= max(8.0, current.font_size * 1.5)
        )
        close = block.page_number == current.page_number and same_line
        can_merge = aligned and close and len(current.text) + len(text) + 1 <= max_chars
        if can_merge:
            current = TextBlock(
                page_number=current.page_number,
                rect=(min(x0, bx0), min(y0, by0), max(x1, bx1), max(y1, by1)),
                text=f"{current.text.strip()} {text}",
                font_size=min(current.font_size, block.font_size),
                color=current.color,
                is_bold=current.is_bold or block.is_bold,
            )
        else:
            result.append(current)
            current = block
    if current is not None:
        result.append(current)
    # Translation batching is handled separately by translate_layout_blocks.
    # Do not merge unrelated lines or whole-page spans here: a large union
    # rectangle can paint over logos, stamps, tables, and whitespace on a scan.
    logger.info("Coalesced OCR layout spans: %s -> %s", len(blocks), len(result))
    return result


def _pdf_color_to_rgb(color: int) -> tuple[float, float, float]:
    return (
        ((color >> 16) & 255) / 255,
        ((color >> 8) & 255) / 255,
        (color & 255) / 255,
    )


def extract_text_blocks(pdf_path: str, max_pages: int | None = None) -> List[TextBlock]:
    """Extract non-empty selectable text fragments in display order.

    This intentionally only supports digital PDFs.  An image-only/scanned PDF
    has no reliable text geometry, so callers can use the normal OCR fallback.
    """
    document = fitz.open(pdf_path)
    blocks: List[TextBlock] = []
    try:
        for page_number, page in enumerate(document):
            if max_pages is not None and page_number >= max_pages:
                break
            for block in page.get_text("dict", sort=True, flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES).get("blocks", []):
                if block.get("type") != 0:
                    continue
                # A worksheet often keeps two answer choices in one PDF
                # block. Redrawing that whole block after translation makes it
                # spill across columns. Use each positioned span as a text box
                # so the original column and answer-key geometry is retained.
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        # Indic PDFs frequently encode zero-width joiners and
                        # direction markers as separate spans.  Keeping those
                        # invisible spans makes every translated word occupy a
                        # tiny box and produces the scattered/overlapping
                        # output seen in Hindi and Marathi documents.
                        text = re.sub(r"[\u200b-\u200f\ufeff]", "", span.get("text", "")).strip()
                        if not text:
                            continue
                        blocks.append(
                            TextBlock(
                                page_number=page_number,
                                rect=tuple(span["bbox"]),
                                text=text,
                                font_size=float(span.get("size", 11)),
                                color=_pdf_color_to_rgb(int(span.get("color", 0))),
                                is_bold=bool(int(span.get("flags", 0)) & 16),
                            )
                        )
    finally:
        document.close()
    return blocks


def has_usable_layout(
    blocks: Iterable[TextBlock], expected_pages: int | None = None,
) -> bool:
    """Return true when the selectable layer represents the document.

    Scanned PDFs exported by mobile scanner apps often contain a handful of
    selectable watermark/date strings even though the actual page is an image.
    A total-character threshold alone misclassifies those files as digital and
    skips Marathi/Indic OCR entirely. When the page count is known, require
    every page in the requested range to have a meaningful text layer; sparse
    or missing pages are routed through Vision/Tesseract instead.
    """
    block_list = list(blocks)
    if sum(len(block.text.strip()) for block in block_list) < 40:
        return False
    if expected_pages and expected_pages > 1:
        page_characters = {
            page: sum(len(block.text.strip()) for block in block_list if block.page_number == page)
            for page in range(expected_pages)
        }
        # A real text PDF can have a short page, but a page with only a few
        # watermark characters is not a usable translation layer. Requiring
        # 20 characters per page avoids the false-positive scan seen in
        # Marathi government notices while retaining short digital pages.
        if any(count < 20 for count in page_characters.values()):
            return False
    return True


def extract_ocr_text_blocks(
    pdf_path: str, source_language: str, max_pages: int | None = None
) -> List[TextBlock]:
    """Extract OCR lines with page coordinates for scanned PDFs.

    The previous fallback produced a new blank A4 document. These blocks let
    us keep the uploaded scan as the canvas and place translated paragraphs in
    their original visual areas.
    """
    document = fitz.open(pdf_path)
    blocks: List[TextBlock] = []
    try:
        language = TESSERACT_LANG_MAP.get(source_language.lower(), "eng")
        page_count = min(document.page_count, max_pages) if max_pages is not None else document.page_count
        for page_number in range(page_count):
            page = document[page_number]
            image = convert_from_path(
                pdf_path, first_page=page_number + 1, last_page=page_number + 1, dpi=300
            )[0]
            data = pytesseract.image_to_data(
                prepare_image_for_ocr(image), lang=language, config="--oem 1 --psm 6",
                output_type=pytesseract.Output.DICT,
            )
            # Keep each OCR line separate. On scans Tesseract can classify an
            # entire page as one paragraph; covering that broad box destroys
            # the page design. Line-level geometry retains headings, rules,
            # stamps, artwork, and document spacing.
            groups: dict[tuple[int, int, int], list[tuple[str, int, int, int, int, float]]] = {}
            for index, word in enumerate(data["text"]):
                word = word.strip()
                confidence = float(data["conf"][index])
                # Low-confidence OCR is usually scanner noise or a broken
                # glyph. Never send it to the translator as if it were text.
                # Keep moderately confident words in scanned documents.  A
                # high threshold drops light glyphs and Indic/Latin mixed
                # lines, leaving source-language fragments visible beside the
                # translated overlay.
                # Ignore punctuation/noise boxes from artwork (for example
                # ``=``, ``|`` and ``&`` picked up from an illustration).
                # Repainting those boxes creates visible white/grey artifacts
                # over logos and cover art while contributing no translatable
                # content. Unicode letters and numbers, including Indic
                # scripts, pass this check.
                if not word or confidence < 35 or not any(char.isalnum() for char in word):
                    continue
                key = (
                    int(data["block_num"][index]), int(data["par_num"][index]),
                    int(data["line_num"][index]),
                )
                groups.setdefault(key, []).append((
                    word, int(data["left"][index]), int(data["top"][index]),
                    int(data["width"][index]), int(data["height"][index]), confidence,
                ))

            scale_x = page.rect.width / image.width
            scale_y = page.rect.height / image.height
            for words in groups.values():
                text = " ".join(word[0] for word in words)
                left = min(word[1] for word in words)
                top = min(word[2] for word in words)
                right = max(word[1] + word[3] for word in words)
                bottom = max(word[2] + word[4] for word in words)
                average_height = sum(word[4] for word in words) / len(words)
                blocks.append(TextBlock(
                    page_number=page_number,
                    rect=(left * scale_x, top * scale_y, right * scale_x, bottom * scale_y),
                    text=text,
                    # Keep OCR translations readable on phones; a 7pt floor
                    # made English/Hindi output appear unnecessarily tiny.
                    font_size=max(9.0, average_height * scale_y * 0.9),
                    color=(0, 0, 0),
                    is_bold=False,
                ))
    finally:
        document.close()
    return blocks


def recover_cover_titles(pdf_path: str, source_language: str, blocks: List[TextBlock]) -> List[TextBlock]:
    """Recover light lettering on broad dark panels omitted by layout OCR."""
    import numpy as np
    from PIL import Image, ImageOps

    lang = {"gujarati": "guj", "hindi": "hin", "marathi": "mar", "english": "eng"}.get(source_language)
    if not lang:
        return blocks
    with fitz.open(pdf_path) as doc:
        page = doc[0]
        scale = min(3, 2200 / max(page.rect.width, page.rect.height))
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale))
    image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).convert("L")
    gray = np.asarray(image)
    recovered = list(blocks)
    # Locate wide runs of solid background above and below inverse text.
    for left, right in [(0, pix.width * 2 // 5), (pix.width * 3 // 5, pix.width)]:
        panel = gray[:, left:right]
        solid = np.where((panel.max(axis=1) < 150) & (panel.std(axis=1) < 6))[0]
        for top, bottom in zip(solid, solid[1:]):
            height = int(bottom - top)
            if not pix.height * .016 < height < pix.height * .12:
                continue
            line = image.crop((left, int(top), right, int(bottom))).point(lambda v: 0 if v > 175 else 255)
            box = ImageOps.invert(line).getbbox()
            if not box or box[0] == 0 or box[2] == line.width:
                continue
            line = line.crop(box)
            if line.width < line.height * 2 or line.width < pix.width * .1:
                continue
            rect = fitz.Rect(left + box[0], int(top) + box[1], left + box[2], int(top) + box[3]) / scale
            if any(rect.intersects(fitz.Rect(b.rect)) for b in blocks):
                continue
            # Condense wide display lettering to typical OCR proportions.
            sample = ImageOps.expand(line.resize((round(line.width * .75), line.height)), 20, 255)
            try:
                data = pytesseract.image_to_data(sample, lang=lang, config="--psm 7",
                                                timeout=15, output_type=pytesseract.Output.DICT)
            except RuntimeError as error:
                # CPU may be throttled between status polls on Cloud Run.
                # Keep earlier successful lines if a later region times out.
                logger.warning("Cover line recognition failed (%s)", type(error).__name__)
                continue
            words = [(w, float(c)) for w, c in zip(data["text"], data["conf"]) if w.strip()]
            if words and min(c for _, c in words) >= 75:
                text = " ".join(w for w, _ in words)
                if any(c.isalpha() for c in text):
                    recovered.append(TextBlock(0, tuple(rect), text, rect.height * .86, (1, 1, 1), True))
            if len(recovered) - len(blocks) >= 4:
                return recovered
    return recovered


def _scan_background_color(page: fitz.Page, rect: fitz.Rect) -> tuple[float, float, float]:
    """Estimate the local scan background from the text box's border.

    Sampling the whole OCR box includes the dark glyphs themselves and turns
    a cover's red/blue/black background into a conspicuous grey or pink block.
    Border pixels are usually untouched artwork, so they produce a much more
    faithful fill when the source text is covered before translation.
    """
    try:
        sample = page.get_pixmap(clip=rect, matrix=fitz.Matrix(0.15, 0.15), alpha=False)
        if sample.width <= 0 or sample.height <= 0:
            return (1, 1, 1)
        pixels = sample.samples
        channels = sample.n
        border: list[tuple[int, ...]] = []
        for y in range(sample.height):
            for x in range(sample.width):
                if x not in {0, sample.width - 1} and y not in {0, sample.height - 1}:
                    continue
                offset = (y * sample.width + x) * channels
                border.append(tuple(pixels[offset:offset + channels]))
        values = border or [tuple(pixels[index:index + channels]) for index in range(0, len(pixels), channels)]
        color = tuple(sorted(pixel[channel] for pixel in values)[len(values) // 2] / 255 for channel in range(3))
        # Most scanned government pages are white. Removing near-white JPEG
        # tint prevents grey replacement bars while preserving genuine colour
        # artwork on covers and certificates.
        return tuple(1.0 if component > 0.82 else component for component in color)
    except Exception:
        return (1, 1, 1)


def _font_path(target_language: str, is_bold: bool) -> str | None:
    font_name = get_language_config(target_language)["font"]
    bundled_fonts = {
        "NotoSans": "NotoSans-Bold.ttf" if is_bold else "NotoSans-Regular.ttf",
        "NotoSansDevanagari": "NotoSansDevanagariWithLatin-Bold.ttf" if is_bold else "NotoSansDevanagariWithLatin-Regular.ttf",
        # The Gujarati-only Noto files omit Latin glyphs. Sarvam correctly
        # preserves useful terms such as "CA" and "PDF", so use the bundled
        # Gujarati + Latin composite rather than rendering those terms as □.
        "NotoSansGujarati": "NotoSansGujaratiWithLatin-Bold.ttf" if is_bold else "NotoSansGujaratiWithLatin-Regular.ttf",
    }
    filename = bundled_fonts.get(font_name)
    return os.path.join(FONTS_DIR, filename) if filename else None


def _fit_font_size(rect: fitz.Rect, original_size: float, text: str) -> float:
    """Start at the original visual type size; never silently create tiny text."""
    if rect.height < original_size * 1.35:
        return max(7.0, min(original_size, rect.height * 0.90))
    return max(8.0, original_size * 0.98)


def _expanded_text_rect(page: fitz.Page, rect: fitz.Rect, original_size: float) -> fitz.Rect:
    """Give an expanded Indic translation room before shrinking its type.

    Digital legal letters often encode each English line as an extremely short
    PDF span. Hindi, Marathi, and Gujarati need more vertical space. Expand
    only into immediately blank space, leaving headers, neighbouring columns,
    and page artwork intact.
    """
    padding = max(3.0, original_size * 0.55)
    top = max(0.0, rect.y0 - padding)
    bottom = min(page.rect.height, rect.y1 + max(padding, original_size * 1.5))
    return fitz.Rect(rect.x0, top, rect.x1, bottom)


def _preserved_prefix(text: str) -> tuple[str, str]:
    """Split an answer-choice marker from its translated content."""
    match = re.match(r"^(\([A-D]\)\s*)", text)
    return (match.group(1), text[match.end():]) if match else ("", text)


def _remove_source_echo(translation: str, source_text: str) -> str:
    """Remove an exact source-span echo returned beside a translation.

    Sarvam can occasionally answer a short Indic heading with both the
    original phrase and its English translation (for example,
    ``अध्याय 1 Chapter 1``). The source is already present on the canvas and
    drawing that echoed phrase creates the visible collisions reported by
    customers. Only an exact normalized source-span match is removed, so
    legitimate translated words are left untouched.
    """
    source = re.sub(r"[\u200b-\u200f\ufeff]", "", source_text).strip()
    value = re.sub(r"[\u200b-\u200f\ufeff]", "", translation).strip()
    if not source or not value or source == value:
        return value
    source_compact = re.sub(r"\s+", " ", source)
    value_compact = re.sub(r"\s+", " ", value)
    if source_compact not in value_compact:
        return value
    cleaned = value_compact.replace(source_compact, "", 1)
    return cleaned.strip(" \t\r\n-–—:;,.|/")


def _normalise_vision_table(text: str) -> str:
    """Turn Vision's HTML table output into readable rows for PDF drawing."""
    if "<table" not in text.lower():
        return text
    value = re.sub(r"(?i)</tr\s*>", "\n", text)
    value = re.sub(r"(?i)</t[dh]\s*>", "    ", value)
    value = re.sub(r"(?i)<br\s*/?>", "\n", value)
    value = re.sub(r"<[^>]+>", "", value)
    rows = [" ".join(unescape(row).split()) for row in value.splitlines()]
    return "\n".join(row for row in rows if row)


def _vision_table_rows(text: str) -> list[list[str]]:
    """Extract cells from a Sarvam Vision HTML table without extra packages."""
    rows: list[list[str]] = []
    for row in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", text):
        cells = []
        for cell in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", row):
            value = re.sub(r"<[^>]+>", "", cell)
            value = " ".join(unescape(value).split())
            if value:
                cells.append(value)
        if cells:
            rows.append(cells)
    return rows


def _draw_vision_table(
    page: fitz.Page,
    rect: fitz.Rect,
    table_html: str,
    font_name: str,
    font_path: str | None,
    target_language: str,
) -> bool:
    """Rebuild Vision's table block as a legible two-column PDF table."""
    rows = _vision_table_rows(table_html)
    if len(rows) < 2:
        return False
    rect += (0.5, 0.5, -0.5, -0.5)
    header, data_rows = rows[0], rows[1:]
    left_edge = rect.x0
    split = rect.x0 + rect.width * 0.84
    header_height = min(22, max(15, rect.height * 0.045))
    page.draw_rect(fitz.Rect(rect.x0, rect.y0, rect.x1, rect.y0 + header_height), color=None, fill=(0.20, 0.43, 0.07), overlay=True)
    text_kwargs = {
        "fontname": font_name if font_path else "helv",
        "fontfile": font_path,
        "color": (1, 1, 1),
        "lineheight": 1.0,
        "overlay": True,
    }
    page.insert_textbox(fitz.Rect(left_edge + 4, rect.y0 + 1, split - 3, rect.y0 + header_height - 1), header[0], fontsize=10, **text_kwargs)
    if len(header) > 1:
        page.insert_textbox(fitz.Rect(split + 3, rect.y0 + 1, rect.x1 - 4, rect.y0 + header_height - 1), header[-1], fontsize=10, align=2, **text_kwargs)

    # Allocate taller rows to longer translated entries, while retaining the
    # original table's hierarchy and page-number column.
    weights = [max(1.0, (len(row[0]) if row else 0) / 43) for row in data_rows]
    available = rect.height - header_height
    unit = available / sum(weights)
    font_size = max(7.0, min(10.5, unit * 0.48))
    y = rect.y0 + header_height
    for row, weight in zip(data_rows, weights):
        row_height = unit * weight
        row_rect = fitz.Rect(rect.x0, y, rect.x1, y + row_height)
        left_rect = fitz.Rect(rect.x0 + 4, y + 1, split - 4, y + row_height - 1)
        right_rect = fitz.Rect(split + 4, y + 1, rect.x1 - 4, y + row_height - 1)
        page.insert_textbox(left_rect, row[0], fontname=font_name if font_path else "helv", fontfile=font_path, fontsize=font_size, color=(0.08, 0.08, 0.08), lineheight=1.02, overlay=True)
        if len(row) > 1:
            number = row[-1]
            badge = fitz.Rect(max(split + 4, rect.x1 - 35), y + 3, rect.x1 - 5, min(y + row_height - 3, y + 21))
            page.draw_rect(badge, color=None, fill=(0.88, 0.88, 0.88), overlay=True)
            page.insert_textbox(right_rect, number, fontname=font_name if font_path else "helv", fontfile=font_path, fontsize=font_size, color=(0.08, 0.08, 0.08), align=2, overlay=True)
        page.draw_line((rect.x0, y + row_height), (rect.x1, y + row_height), color=(0.0, 0.65, 0.95), width=0.7, overlay=True)
        y += row_height
    return True


def _is_static_label(text: str) -> bool:
    """Avoid translating answer-key labels and numeric response grids."""
    compact = text.strip()
    return bool(
        re.fullmatch(r"[\d\s.()\[\],:;A-D]+", compact)
        or compact.upper() in {"ANSWER KEY", "ANSWERS"}
    )


def _expanded_redaction_rect(rect: fitz.Rect, page: fitz.Page) -> fitz.Rect:
    """Return a small bleed around a text span before redacting it.

    PDF span bboxes describe the font's nominal advance box, not always the
    full painted glyph (this is especially common with Indic combining marks
    and zero-width shaping spans).  Redacting the exact bbox can therefore
    leave source glyphs behind when the translated text is painted over it.
    A bounded 2.5pt bleed catches those glyphs while staying inside the page
    and avoiding neighbouring lines or artwork.
    """
    # A few PDFs split a single visual word across adjacent spans and place
    # combining marks just outside the nominal span bbox.  A slightly wider
    # bleed removes those remnants without reaching the next line.
    bleed = 2.5
    return fitz.Rect(
        max(page.rect.x0, rect.x0 - bleed),
        max(page.rect.y0, rect.y0 - bleed),
        min(page.rect.x1, rect.x1 + bleed),
        min(page.rect.y1, rect.y1 + bleed),
    )


def _expanded_scan_rect(rect: fitz.Rect, page: fitz.Page) -> fitz.Rect:
    """Bleed OCR lanes before covering text on a scanned-page background.

    OCR boxes commonly stop at the last dark pixel.  The source raster can
    still contain anti-aliased glyph edges just outside that box, which show
    through as stray English fragments in the translated PDF.  A small bleed
    removes those pixels while keeping adjacent rules, columns, and artwork.
    """
    horizontal_bleed = min(2.0, rect.width * 0.02)
    vertical_bleed = min(1.5, rect.height * 0.08)
    return fitz.Rect(
        max(page.rect.x0, rect.x0 - horizontal_bleed),
        max(page.rect.y0, rect.y0 - vertical_bleed),
        min(page.rect.x1, rect.x1 + horizontal_bleed),
        min(page.rect.y1, rect.y1 + vertical_bleed),
    )


def _expanded_scan_translation_rect(
    block: TextBlock, page: fitz.Page, blocks: List[TextBlock]
) -> fitz.Rect:
    """Give OCR translations a usable line width without changing the page.

    OCR boxes contain only the detected source glyphs.  Hindi/Marathi text is
    often longer than the English line, so drawing into that narrow box makes
    PyMuPDF reject the textbox and leaves the translated preview blank.  Use
    the page's existing text column to the right and stop before the next OCR
    line; this keeps the original artwork as the canvas while providing room
    for Indic wrapping.
    """
    rect = fitz.Rect(block.rect)
    next_y = min(
        (
            other.rect[1]
            for other in blocks
            if other.page_number == block.page_number
            and other.rect[1] > rect.y1 + 1
        ),
        default=page.rect.height - 18,
    )
    left_margin = max(page.rect.x0, rect.x0 - 1.5)
    right_margin = min(page.rect.x1 - 18, max(rect.x1 + 12, page.rect.x1 - 34))
    top = max(page.rect.y0, rect.y0 - 1.0)
    bottom = min(page.rect.height - 8, max(rect.y1 + 2.0, next_y - 1.5))
    return fitz.Rect(left_margin, top, right_margin, bottom)


def create_layout_preserved_pdf(
    source_pdf_path: str,
    blocks: List[TextBlock],
    translated_blocks: List[str],
    output_path: str,
    target_language: str,
    source_language: str = "english",
    page_limit: int | None = None,
    scan_overlay: bool = False,
) -> dict:
    """Write a translated PDF that retains the original visual design.

    Untranslated or too-short blocks are deliberately not redacted; numbers,
    names, and short labels remain visible rather than disappearing.
    """
    if len(blocks) != len(translated_blocks):
        raise ValueError("Each layout block must have exactly one translation")

    # Leave unchanged labels, failed translations and OCR noise in the artwork.
    pairs = [(b, t) for b, t in zip(blocks, translated_blocks)
             if t.strip() and b.text.strip() != t.strip()
             and not (scan_overlay and ("???" in t or not any(c.isalpha() for c in b.text)))]
    blocks = [b for b, _ in pairs]
    translated_blocks = [t for _, t in pairs]
    document = fitz.open(source_pdf_path)
    replaced = 0
    overflowed = 0
    try:
        if page_limit is not None and document.page_count > page_limit:
            document.delete_pages(page_limit, document.page_count - 1)

        for page in document:
            regular_font = _font_path(target_language, False)
            bold_font = _font_path(target_language, True)
            source_regular_font = _font_path(source_language, False)
            source_bold_font = _font_path(source_language, True)
            if regular_font:
                page.insert_font(fontname="LipiTranslateRegular", fontfile=regular_font)
                page.insert_font(fontname="LipiTranslateBold", fontfile=bold_font)
            if source_regular_font:
                page.insert_font(fontname="LipiTranslateSourceRegular", fontfile=source_regular_font)
                page.insert_font(fontname="LipiTranslateSourceBold", fontfile=source_bold_font)

        dark_lanes = set()
        # Digital PDFs can redact only selectable text. A scanned page has no
        # text layer, so lightly cover OCR text lanes before placing the
        # translation; the original page artwork remains the canvas.
        for block, translation in zip(blocks, translated_blocks):
            if _is_static_label(block.text):
                continue
            # OCR providers can still return isolated punctuation for lines
            # inside illustrations. Never cover or repaint those tokens on a
            # scan: the original artwork is more accurate than a guessed
            # replacement glyph.
            if scan_overlay and not any(char.isalnum() for char in block.text):
                continue
            if scan_overlay and not any(char.isalnum() for char in translation):
                continue
            rect = fitz.Rect(block.rect)
            if scan_overlay:
                cover_rect = _expanded_scan_rect(rect, document[block.page_number])
                background = _scan_background_color(document[block.page_number], cover_rect)
                if sum(background) < 1.4:
                    dark_lanes.add(block)
                document[block.page_number].draw_rect(
                    cover_rect, color=None,
                    fill=background, overlay=True,
                )
            else:
                page = document[block.page_number]
                # Span bboxes can stop short of Indic combining marks.  Use a
                # tiny bleed so the source glyph is removed completely before
                # the translated text is inserted.
                page.add_redact_annot(
                    _expanded_redaction_rect(rect, page), fill=False, cross_out=False
                )

        if not scan_overlay:
            for page in document:
                page.apply_redactions(images=0, graphics=0, text=0)

        for block, translation in zip(blocks, translated_blocks):
            prefix, source_content = _preserved_prefix(block.text)
            if _is_static_label(block.text):
                continue
            is_vision_table = "<table" in translation.lower()
            page = document[block.page_number]
            font_path = _font_path(target_language, block.is_bold)
            font_name = "LipiTranslateBold" if block.is_bold else "LipiTranslateRegular"
            rect = fitz.Rect(block.rect)
            # Keep text inside its original visual lane and avoid table lines.
            rect += (0.5, 0.25, -0.5, -0.25)
            if is_vision_table and _draw_vision_table(
                page, rect, translation, font_name, font_path, target_language
            ):
                replaced += 1
                continue
            translation = _normalise_vision_table(translation)
            if "\n" not in translation:
                translation = " ".join(translation.split())
            translation = _remove_source_echo(translation, block.text)
            if prefix:
                _, translation = _preserved_prefix(translation)
                # Preserve the source choice marker exactly once. Sarvam
                # usually returns it too, but the redaction removes the
                # original PDF text, so it must be part of the replacement.
                translation = f"{prefix}{translation}"
            if not translation:
                # The provider can reject an isolated span.  Keep that span
                # readable after the source layer was cleared rather than
                # allowing the old glyphs to remain beside nearby output.
                translation = source_content.strip()
            if not translation:
                continue
            ink = (1, 1, 1) if block in dark_lanes else block.color
            size = _fit_font_size(rect, block.font_size, translation)
            if scan_overlay:
                size = max(8.5, size)
            # Use MuPDF's shaping engine for Indic vowel signs and conjuncts.
            if (scan_overlay or (font_path and re.search(r"[\u0900-\u0dff]", translation))) and not rect.is_empty:
                rgb = "".join(f"{round(channel * 255):02x}" for channel in ink)
                face = (f"@font-face {{font-family: Lipi; src: url({os.path.basename(font_path)});}}" if font_path else "")
                css = face + (f"body {{margin:0;font-family:Lipi;font-size:{size}pt;line-height:1.12;color:#{rgb};}}")
                spare, _ = page.insert_htmlbox(
                    rect, escape(translation).replace("\n", "<br>"), css=css,
                    archive=fitz.Archive(os.path.dirname(font_path)) if font_path else None, scale_low=0,
                )
                if spare >= 0:
                    replaced += 1
                    continue
            result = -1
            # Tables and long translated cells need a measured shrink loop;
            # two fixed attempts produced clipped/blank output.
            while size >= 7.0 and result < 0:
                result = page.insert_textbox(
                    rect, translation,
                    fontname=font_name if font_path else ("hebo" if block.is_bold else "helv"),
                    fontfile=font_path, fontsize=size, color=ink,
                    lineheight=1.05, overlay=True,
                )
                if result < 0:
                    size = max(6.75, size * 0.82)
            # For digital source PDFs, do a second measured attempt with a
            # modest vertical expansion before declaring the text missing.
            # This avoids the old behaviour where translated legal headings
            # simply disappeared when an Indic sentence was longer.
            if result < 0:
                expanded_rect = (
                    _expanded_scan_translation_rect(block, page, blocks)
                    if scan_overlay
                    else _expanded_text_rect(page, rect, block.font_size)
                )
                size = max(7.0, min(block.font_size * 0.88, 10.5))
                if scan_overlay:
                    size = max(8.0, size)
                while size >= 6.75 and result < 0:
                    result = page.insert_textbox(
                        expanded_rect, translation,
                        fontname=font_name if font_path else ("hebo" if block.is_bold else "helv"),
                        fontfile=font_path, fontsize=size, color=ink,
                        lineheight=1.0, overlay=True,
                    )
                    if result < 0:
                        size *= 0.82
            if result < 0:
                overflowed += 1
                # ``insert_textbox`` may paint a partial string before
                # returning a negative spare-space value. The source text has
                # already been redacted, so restoring it here would paint the
                # original Indic heading over that partial translation and
                # produce the mixed-language collisions seen in production.
                # Keep the translated layer only and surface the overflow in
                # logs/metadata rather than reintroducing the source glyphs.
                logger.warning(
                    "Translation did not fit text block on page %s; keeping translated layer: %s",
                    block.page_number + 1, translation[:80],
                )
            else:
                replaced += 1

        document.set_metadata({**document.metadata, "producer": "LipiTranslate - layout preserved"})
        document.save(output_path, garbage=4, deflate=True)
    finally:
        document.close()

    return {"replaced_blocks": replaced, "overflowed_blocks": overflowed}


def append_payment_required_page(output_path: str, total_pages: int) -> None:
    """Append a clear lock screen without sending more text to Sarvam."""
    document = fitz.open(output_path)
    try:
        reference = document[0].rect if document.page_count else fitz.paper_rect("a4")
        page = document.new_page(width=reference.width, height=reference.height)
        page.draw_rect(page.rect, color=None, fill=(0.02, 0.09, 0.16), overlay=False)
        panel = fitz.Rect(48, reference.height * 0.24, reference.width - 48, reference.height * 0.70)
        page.draw_rect(panel, color=(0.1, 0.75, 0.85), fill=(0.04, 0.16, 0.24), width=1.2)
        page.insert_textbox(
            fitz.Rect(panel.x0 + 30, panel.y0 + 42, panel.x1 - 30, panel.y0 + 105),
            "Payment required for the remaining pages",
            fontname="hebo", fontsize=21, color=(1, 1, 1), align=1,
        )
        page.insert_textbox(
            fitz.Rect(panel.x0 + 44, panel.y0 + 125, panel.x1 - 44, panel.y0 + 230),
            f"This document has {total_pages} pages. You received a translated first-page preview; the remaining pages are locked.",
            fontname="helv", fontsize=12, color=(0.82, 0.88, 0.92), align=1, lineheight=1.4,
        )
        page.insert_textbox(
            fitz.Rect(panel.x0 + 44, panel.y0 + 250, panel.x1 - 44, panel.y0 + 310),
            "Full-document translation will be available after payment is enabled.",
            fontname="hebo", fontsize=13, color=(0.3, 0.88, 0.92), align=1,
        )
        document.save(output_path + ".preview", garbage=4, deflate=True)
    finally:
        document.close()
    os.replace(output_path + ".preview", output_path)
