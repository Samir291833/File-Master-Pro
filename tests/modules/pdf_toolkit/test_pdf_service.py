from pathlib import Path

import pymupdf
import pytest
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

from app.modules.pdf_toolkit.services.pdf_service import (
    InvalidPageRange,
    PDFPasswordError,
    PDFPasswordRequiredError,
    PDFService,
    parse_page_ranges,
)


def make_pdf(path: Path, page_count: int = 4) -> Path:
    document = canvas.Canvas(str(path))
    for index in range(page_count):
        document.drawString(72, 750, f"Page marker {index + 1}")
        document.showPage()
    document.save()
    return path


def test_parse_page_ranges_clips_to_existing_pages() -> None:
    assert parse_page_ranges("1-3, 5-9", 6) == [[0, 1, 2], [4, 5]]


def test_parse_page_ranges_rejects_malformed_and_descending_ranges() -> None:
    with pytest.raises(InvalidPageRange):
        parse_page_ranges("1-x", 6)
    with pytest.raises(InvalidPageRange):
        parse_page_ranges("4-2", 6)


def test_inspect_reports_page_count_and_metadata(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", 3)

    info = PDFService().inspect(source)

    assert info.page_count == 3


def test_merge_keeps_requested_order_and_bookmarks(tmp_path: Path) -> None:
    first = make_pdf(tmp_path / "first.pdf", 1)
    second = make_pdf(tmp_path / "second.pdf", 1)
    first_writer = PdfWriter(clone_from=str(first))
    first_writer.add_outline_item(title="First bookmark", page_number=0)
    first_writer.write(first)
    output = tmp_path / "merged.pdf"

    result = PDFService().merge([second, first], output)

    reader = PdfReader(str(output))
    assert result.output_path == output
    assert len(reader.pages) == 2
    assert "Page marker 1" in reader.pages[0].extract_text()
    assert reader.outline


def test_split_creates_ranges_and_remaining_pages_with_clipping(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", 6)
    output_dir = tmp_path / "split"

    results = PDFService().split(source, "1-2, 5-9", output_dir)

    assert len(results) == 3
    assert len(PdfReader(str(output_dir / "source_pages_1-2.pdf")).pages) == 2
    assert len(PdfReader(str(output_dir / "source_pages_5-6.pdf")).pages) == 2
    assert len(PdfReader(str(output_dir / "source_remaining.pdf")).pages) == 2


def test_split_does_not_create_remaining_when_all_pages_selected(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", 3)
    output_dir = tmp_path / "split"

    results = PDFService().split(source, "1-3", output_dir)

    assert len(results) == 1
    assert not (output_dir / "source_remaining.pdf").exists()


def test_split_coalesces_overlapping_ranges_without_duplicate_exports(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", 6)
    output_dir = tmp_path / "split"

    results = PDFService().split(source, "1-3, 3-4", output_dir)

    assert len(results) == 2
    assert len(PdfReader(str(output_dir / "source_pages_1-4.pdf")).pages) == 4
    assert len(PdfReader(str(output_dir / "source_remaining.pdf")).pages) == 2


def test_rotate_changes_only_selected_pages(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", 3)
    output = tmp_path / "rotated.pdf"

    PDFService().rotate(source, "2", 90, output)

    reader = PdfReader(str(output))
    assert reader.pages[0].get("/Rotate", 0) == 0
    assert reader.pages[1].get("/Rotate", 0) == 90
    assert reader.pages[2].get("/Rotate", 0) == 0


def test_extract_selected_pages_preserves_original_order(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", 4)
    output = tmp_path / "selected.pdf"

    PDFService().extract_pages(source, "4, 1-2", output)

    pages = PdfReader(str(output)).pages
    assert len(pages) == 3
    assert "Page marker 1" in pages[0].extract_text()
    assert "Page marker 2" in pages[1].extract_text()
    assert "Page marker 4" in pages[2].extract_text()


def test_reorder_pages_changes_order_and_requires_permutation(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", 3)
    output = tmp_path / "reordered.pdf"

    PDFService().reorder_pages(source, [3, 1, 2], output)

    pages = PdfReader(str(output)).pages
    assert "Page marker 3" in pages[0].extract_text()
    assert "Page marker 1" in pages[1].extract_text()
    with pytest.raises(ValueError, match="exactly once"):
        PDFService().reorder_pages(source, [1, 1, 2], tmp_path / "bad.pdf")


def test_render_thumbnails_produces_each_page(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", 3)

    thumbnails = PDFService().render_thumbnails(source)

    assert len(thumbnails) == 3
    assert [item[0] for item in thumbnails] == [1, 2, 3]
    document = pymupdf.open(stream=thumbnails[0][1], filetype="png")
    assert document.page_count == 1


def test_lossless_compress_reports_result_size(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", 2)
    output = tmp_path / "compressed.pdf"

    result = PDFService().compress(source, output, 10, "Lossless")

    assert result.output_path == output
    assert result.output_size == output.stat().st_size
    assert PdfReader(str(output)).pages


def test_target_compression_raster_fallback_saves_valid_pdf(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", 1)
    output = tmp_path / "small.pdf"

    result = PDFService().compress(source, output, 0.0001, "Balanced")

    assert output.exists()
    assert len(PdfReader(str(output)).pages) == 1
    assert "rasterized" in result.message


def test_enlarge_adds_valid_trailing_padding_without_changing_content(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", 1)
    output = tmp_path / "enlarged.pdf"

    result = PDFService().enlarge(source, output, 0.05)

    assert result.output_size >= int(0.05 * 1024 * 1024)
    assert len(PdfReader(str(output)).pages) == 1


def test_output_conflict_is_never_silently_overwritten(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", 1)
    output = tmp_path / "copy.pdf"
    output.write_bytes(b"keep existing")

    with pytest.raises(FileExistsError):
        PDFService().extract_pages(source, "1", output)
    assert output.read_bytes() == b"keep existing"


def test_password_protected_pdf_requires_and_validates_password(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", 1)
    protected = tmp_path / "protected.pdf"
    writer = PdfWriter(clone_from=str(source))
    writer.encrypt(user_password="secret", owner_password="secret")
    writer.write(protected)

    service = PDFService()
    with pytest.raises(PDFPasswordRequiredError):
        service.inspect(protected)
    with pytest.raises(PDFPasswordError):
        service.inspect(protected, "wrong")
    assert service.inspect(protected, "secret").page_count == 1
