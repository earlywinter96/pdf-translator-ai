import fitz

from app.services.sarvam_document_translation import (
    create_page_subset,
    detect_document_genre,
    language_code,
    validate_rendered_output,
)


def test_language_codes_are_bcp47():
    assert language_code("Hindi") == "hi-IN"
    assert language_code("gujarati") == "gu-IN"
    assert language_code("en-IN") == "en-IN"


def test_legal_document_is_classified_from_official_markers(tmp_path):
    source = tmp_path / "notice.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((40, 60), "Government Department Notice under Section 77A")
    document.save(source)
    document.close()
    assert detect_document_genre(str(source), "english") == "LEGAL"


def test_non_legal_document_defaults_to_non_fiction(tmp_path):
    source = tmp_path / "story.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((40, 60), "A short story about a family and a journey.")
    document.save(source)
    document.close()
    assert detect_document_genre(str(source), "english") == "NON_FICTION"


def test_page_subset_contains_only_requested_prefix(tmp_path):
    source = tmp_path / "three-pages.pdf"
    document = fitz.open()
    for index in range(3):
        page = document.new_page()
        page.insert_text((40, 60), f"Page {index + 1}")
    document.save(source)
    document.close()
    subset_path, created = create_page_subset(str(source), 2)
    assert created is True
    with fitz.open(subset_path) as subset:
        assert subset.page_count == 2
        assert "Page 1" in subset[0].get_text()
        assert "Page 2" in subset[1].get_text()


def test_render_validation_rejects_blank_translation(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "output.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((40, 60), "This page contains visible source content " * 4)
    document.save(source)
    document.close()
    blank = fitz.open()
    blank.new_page()
    blank.save(output)
    blank.close()
    try:
        validate_rendered_output(str(source), str(output))
    except RuntimeError as error:
        assert "lost visible content" in str(error)
    else:
        raise AssertionError("blank provider output should be rejected")


def test_export_status_uses_export_id_or_target_language(tmp_path, monkeypatch):
    from unittest.mock import Mock
    from app.services import sarvam_document_translation as service

    monkeypatch.setenv("SARVAM_API_KEY", "test-only")
    source = tmp_path / "sample.pdf"
    with fitz.open() as doc:
        doc.new_page()
        doc.save(source)
    for export, expected in [({"export_id": "one"}, {"export_id": "one"}), ({}, {"lang": "hi-IN"})]:
        session = Mock()
        monkeypatch.setattr(service.requests, "Session", lambda: session)
        session.post.side_effect = [
            Mock(json=lambda: {"job_id": "job", "upload_url": "upload"}),
            Mock(json=lambda: {}), Mock(json=lambda: export),
        ]
        session.get.side_effect = [
            Mock(json=lambda: {"job_state": "Completed"}),
            Mock(json=lambda: {"export_state": "Completed", "download_url": "download"}),
            Mock(content=source.read_bytes()),
        ]
        output = tmp_path / "translated.pdf"
        service.translate_pdf_sync(str(source), str(output), "english", "hindi")
        assert session.get.call_args_list[1].kwargs["params"] == expected
        assert output.read_bytes() == source.read_bytes()
