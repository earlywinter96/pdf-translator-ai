import fitz


def test_bilingual_english_target_skips_english_and_retries_wrong_script():
    import asyncio
    from app.services.hybrid_translator import HybridTranslatorV2

    class FakeTranslator:
        calls = []

        async def translate(self, text, *args, **kwargs):
            self.calls.append(text)
            return {"success": True, "translated_text": "ગુજરાતી" if len(self.calls) == 1 else "Questions"}

    client = FakeTranslator()
    translator = HybridTranslatorV2("gujarati", "english", sarvam_translator=client)
    translated = asyncio.run(translator.translate_layout_blocks(["પ્રશ્નો", "English instructions"]))
    assert translated == ["Questions", "English instructions"]
    assert client.calls == ["પ્રશ્નો", "પ્રશ્નો"]

from app.services.sarvam_vision import _bbox_to_rect, _document_parse_method


def test_bbox_scales_when_orientation_matches():
    page = fitz.open().new_page(width=100, height=200)
    assert _bbox_to_rect([10, 20, 30, 60], page, 100, 200) == (10, 20, 30, 60)


def test_bbox_rotates_portrait_metadata_for_landscape_pdf():
    page = fitz.open().new_page(width=200, height=100)
    rect = _bbox_to_rect([10, 20, 30, 60], page, 100, 200)
    assert rect == (140.0, 10.0, 180.0, 30.0)


def test_document_ai_prefers_current_parse_operation():
    def parse(**kwargs):
        return kwargs

    def digitise(**kwargs):
        return kwargs

    client = type("DocAI", (), {"parse": parse, "digitise": digitise})()
    assert _document_parse_method(client).__name__ == "parse"


def test_document_ai_keeps_legacy_digitise_fallback():
    def digitise(**kwargs):
        return kwargs

    client = type("DocAI", (), {"digitise": digitise})()
    assert _document_parse_method(client).__name__ == "digitise"


def test_parse_documents_keep_positioned_titles_and_skip_artwork():
    from app.services.sarvam_vision import _page_payloads, _blocks_from_metadata
    data = {"documents": [{"pages": [{"page_num": 1, "blocks": [
        {"layout_tag": "section-title", "text": "વાર્તા સંગ્રહ", "bbox_norm": [0.5, 0.3, 0.9, 0.4]},
        {"layout_tag": "signature", "text": "Signed", "bbox_norm": [0.1, 0.8, 0.3, 0.9]},
    ]}]}]}
    with fitz.open() as doc:
        page = doc.new_page(width=500, height=700)
        blocks = _blocks_from_metadata(_page_payloads(data)[0], page, 0)
        assert len(blocks) == 1
        assert blocks[0].rect == (250, 210, 450, 280)
        assert blocks[0].is_bold
