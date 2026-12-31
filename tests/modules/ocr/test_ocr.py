from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from docx import Document
from pymupdf import open as open_pdf
from reportlab.pdfgen import canvas

from app.modules.ocr.services.ocr_engine import available_languages, configure_tesseract_environment
from app.modules.ocr.services.ocr_service import OCRService, UnsupportedOCRInputError


def create_text_image(path: Path, text: str = "OCR test 123") -> None:
    image = Image.new("RGB", (600, 140), "white")
    ImageDraw.Draw(image).text((20, 40), text, fill="black")
    image.save(path)


def test_ocr_language_models_are_available() -> None:
    languages = available_languages()
    assert "eng" in languages
    assert {"eng", "spa", "fra", "deu", "jpn"}.issubset(set(languages))


def test_tesseract_environment_resolves_executable() -> None:
    executable = configure_tesseract_environment()
    assert executable.lower().endswith("tesseract.exe")


def test_extract_text_from_image(tmp_path: Path) -> None:
    source = tmp_path / "text.png"
    create_text_image(source)

    text = OCRService().extract_text(source, "eng", False, True)

    assert "test" in text.lower()
    assert "123" in text


def test_extract_text_without_preprocessing(tmp_path: Path) -> None:
    source = tmp_path / "text.jpg"
    create_text_image(source)

    text = OCRService().extract_text(source, "eng", False, False)

    assert text


def test_extract_text_from_multipage_pdf(tmp_path: Path) -> None:
    source = tmp_path / "pages.pdf"
    pdf = canvas.Canvas(str(source))
    pdf.drawString(72, 750, "First OCR page")
    pdf.showPage()
    pdf.drawString(72, 750, "Second OCR page")
    pdf.save()

    text = OCRService().extract_text(source, "eng", False, True)

    assert "First" in text or "page" in text.lower()
    assert "Second" in text or "page" in text.lower()


def test_save_extracted_text_as_txt(tmp_path: Path) -> None:
    output = tmp_path / "extracted.txt"

    result = OCRService().save_text("OCR result", output, "TXT")

    assert result == output
    assert output.read_text(encoding="utf-8") == "OCR result"


def test_save_extracted_text_as_docx(tmp_path: Path) -> None:
    output = tmp_path / "extracted.docx"

    result = OCRService().save_text("OCR result", output, "DOCX")

    assert result == output
    assert Document(output).paragraphs[0].text == "OCR result"


def test_save_extracted_text_as_pdf(tmp_path: Path) -> None:
    output = tmp_path / "extracted.pdf"

    result = OCRService().save_text("OCR result", output, "PDF")

    assert result == output
    assert output.stat().st_size > 0


def test_existing_output_requires_confirmation_at_service(tmp_path: Path) -> None:
    output = tmp_path / "extracted.txt"
    output.write_text("existing", encoding="utf-8")

    with pytest.raises(FileExistsError):
        OCRService().save_text("new text", output, "TXT")


def test_missing_input(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        OCRService().extract_text(tmp_path / "missing.png", "eng")


def test_unsupported_input(tmp_path: Path) -> None:
    source = tmp_path / "document.txt"
    source.write_text("not an OCR image", encoding="utf-8")

    with pytest.raises(UnsupportedOCRInputError):
        OCRService().extract_text(source, "eng")


def test_empty_text_is_rejected_for_output(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="No text"):
        OCRService().save_text("", tmp_path / "empty.txt", "TXT")


def test_cancelled_image_operation(tmp_path: Path) -> None:
    source = tmp_path / "text.png"
    create_text_image(source)

    with pytest.raises(InterruptedError):
        OCRService().extract_text(source, "eng", False, False, cancelled=lambda: True)


def test_preprocess_callback_reports_progress(tmp_path: Path) -> None:
    source = tmp_path / "text.png"
    create_text_image(source)
    updates: list[tuple[int, str]] = []

    OCRService().extract_text(
        source,
        "eng",
        False,
        True,
        progress=lambda value, message: updates.append((value, message)),
    )

    assert updates
    assert updates[-1][0] == 100
