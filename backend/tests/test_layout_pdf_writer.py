import fitz

from app.services.layout_pdf_writer import (
    TextBlock,
    _expanded_scan_translation_rect,
    coalesce_ocr_blocks,
    has_usable_layout,
)


def _block(page: int, text: str) -> TextBlock:
    return TextBlock(
        page_number=page,
        rect=(0, 0, 100, 20),
        text=text,
        font_size=12,
        color=(0, 0, 0),
        is_bold=False,
    )


def test_sparse_text_layer_is_not_treated_as_a_two_page_layout():
    # Scanner exports can leave a watermark/date layer on only one page. It
    # must be routed through Indic OCR instead of skipping OCR entirely.
    blocks = [_block(0, "2025 International drcspune@gmail.com")]

    assert not has_usable_layout(blocks, expected_pages=2)


def test_complete_two_page_text_layer_remains_layout_preserved():
    blocks = [
        _block(0, "Marathi notice content " * 3),
        _block(1, "Second Marathi page content " * 3),
    ]

    assert has_usable_layout(blocks, expected_pages=2)


def test_single_page_short_document_keeps_existing_layout_behavior():
    blocks = [_block(0, "A short digital page with enough text to preserve")]

    assert has_usable_layout(blocks, expected_pages=1)


def test_ocr_coalescing_keeps_blocks_bounded_for_scan_layouts():
    blocks = [
        TextBlock(0, (0, 0, 40, 10), "First", 10, (0, 0, 0), False),
        TextBlock(0, (42, 0, 82, 10), "line", 10, (0, 0, 0), False),
        TextBlock(0, (0, 14, 100, 24), "Second line", 10, (0, 0, 0), False),
    ]

    merged = coalesce_ocr_blocks(blocks, max_chars=700)

    assert len(merged) == 2
    assert merged[0].text == "First line"
    assert merged[1].text == "Second line"


def test_line_coalescing_groups_indic_word_spans_without_zero_width_markers():
    blocks = [
        TextBlock(0, (72, 100, 120, 118), "मॉड्यूल", 14, (0, 0, 0), False),
        TextBlock(0, (120, 100, 150, 118), "\u200c 2\u200c", 14, (0, 0, 0), False),
        TextBlock(0, (150, 100, 230, 118), "टेक्निकल", 14, (0, 0, 0), False),
    ]

    merged = coalesce_ocr_blocks(blocks)

    assert len(merged) == 1
    assert merged[0].text == "मॉड्यूल 2 टेक्निकल"


def test_scan_translation_rect_expands_narrow_ocr_box_for_hindi():
    page = fitz.open().new_page(width=595, height=792)
    block = TextBlock(0, (100, 100, 240, 112), "The title is", 9, (0, 0, 0), False)
    following = TextBlock(0, (100, 120, 240, 132), "The author is", 9, (0, 0, 0), False)

    rect = _expanded_scan_translation_rect(block, page, [block, following])

    assert rect.width > 300
    assert rect.height >= 14
    assert rect.y1 < following.rect[1]


def test_indic_overlay_preserves_artwork_and_unchanged_labels(tmp_path):
    from app.services.layout_pdf_writer import create_layout_preserved_pdf
    source, output = tmp_path / "source.pdf", tmp_path / "output.pdf"
    with fitz.open() as doc:
        page = doc.new_page(width=300, height=150)
        page.draw_rect((220, 10, 290, 90), fill=(1, 0, 0))
        page.insert_text((20, 110), "2025")
        doc.save(source)
    blocks = [
        TextBlock(0, (10, 10, 200, 60), "School", 16, (0, 0, 0), True),
        TextBlock(0, (10, 90, 110, 120), "2025", 12, (0, 0, 0), False),
    ]
    create_layout_preserved_pdf(str(source), blocks, ["विद्यालय", "2025"],
                                str(output), "hindi", scan_overlay=True)
    with fitz.open(output) as doc:
        page = doc[0]
        assert page.get_pixmap().pixel(250, 40) == (255, 0, 0)
        assert page.get_text().count("2025") == 1
        assert min(page.get_pixmap(clip=fitz.Rect(blocks[0].rect)).samples) < 100
