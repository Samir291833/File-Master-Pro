from pathlib import Path

import pytest

from app.modules.file_converter.services.file_converter_service import (
    ExternalToolError,
    FileConverterService,
    UnsupportedConversionError,
)
from app.modules.file_converter.services.conversion_tools import find_ffmpeg, find_libreoffice


def test_format_detection() -> None:
    service = FileConverterService()
    assert service.detect_format("photo.JPG") == "JPG"
    assert service.detect_format("movie.mkv") == "MKV"


def test_detected_format_rejects_unknown(tmp_path: Path) -> None:
    unknown = tmp_path / "archive.rar"
    unknown.write_bytes(b"data")
    with pytest.raises(UnsupportedConversionError):
        FileConverterService().detect_format(unknown)


def test_compatible_outputs_are_format_specific(tmp_path: Path) -> None:
    service = FileConverterService()
    text = tmp_path / "note.txt"
    image = tmp_path / "photo.png"
    video = tmp_path / "movie.mkv"

    assert "PDF" in service.compatible_outputs(text)
    assert "MP3" not in service.compatible_outputs(text)
    assert "JPG" in service.compatible_outputs(image)
    assert "MP4" in service.compatible_outputs(video)


def test_txt_to_html(tmp_path: Path) -> None:
    source = tmp_path / "note.txt"
    source.write_text("hello\nworld", encoding="utf-8")
    output = tmp_path / "note.html"

    result = FileConverterService().convert(source, output, "HTML")

    assert result == output
    assert "hello" in output.read_text(encoding="utf-8")


def test_txt_to_docx(tmp_path: Path) -> None:
    source = tmp_path / "note.txt"
    source.write_text("hello\nworld", encoding="utf-8")
    output = tmp_path / "note.docx"

    result = FileConverterService().convert(source, output, "DOCX")

    assert result == output
    assert output.exists()


def test_txt_to_pdf(tmp_path: Path) -> None:
    source = tmp_path / "note.txt"
    source.write_text("hello", encoding="utf-8")
    output = tmp_path / "note.pdf"

    result = FileConverterService().convert(source, output, "PDF")

    assert result == output
    assert output.stat().st_size > 0


def test_pdf_to_txt(tmp_path: Path) -> None:
    source = tmp_path / "document.pdf"
    from reportlab.pdfgen import canvas

    pdf = canvas.Canvas(str(source))
    pdf.drawString(72, 750, "convert this text")
    pdf.save()

    output = tmp_path / "document.txt"
    result = FileConverterService().convert(source, output, "TXT")

    assert result == output
    assert "convert this text" in output.read_text(encoding="utf-8")


def test_html_to_txt(tmp_path: Path) -> None:
    source = tmp_path / "page.html"
    source.write_text("<html><body><h1>Hello</h1><p>World</p></body></html>", encoding="utf-8")
    output = tmp_path / "page.txt"

    result = FileConverterService().convert(source, output, "TXT")

    assert "Hello" in output.read_text(encoding="utf-8")


def test_png_to_jpg(tmp_path: Path) -> None:
    from PIL import Image

    source = tmp_path / "image.png"
    Image.new("RGBA", (32, 32), (100, 150, 200, 255)).save(source)
    output = tmp_path / "image.jpg"

    result = FileConverterService().convert(source, output, "JPG")

    assert result == output
    with Image.open(output) as image:
        assert image.format == "JPEG"


def test_png_to_webp(tmp_path: Path) -> None:
    from PIL import Image

    source = tmp_path / "image.png"
    Image.new("RGB", (32, 32), (100, 150, 200)).save(source)
    output = tmp_path / "image.webp"

    result = FileConverterService().convert(source, output, "WEBP")

    assert result == output
    with Image.open(output) as image:
        assert image.format == "WEBP"


def test_pdf_to_png(tmp_path: Path) -> None:
    from reportlab.pdfgen import canvas

    source = tmp_path / "page.pdf"
    pdf = canvas.Canvas(str(source))
    pdf.drawString(72, 750, "render page")
    pdf.save()
    output = tmp_path / "page.png"

    result = FileConverterService().convert(source, output, "PNG")

    assert result == output
    assert output.stat().st_size > 0


def test_docx_to_pdf_with_libreoffice(tmp_path: Path) -> None:
    source = tmp_path / "document.docx"
    from docx import Document

    document = Document()
    document.add_paragraph("LibreOffice test")
    document.save(source)
    output = tmp_path / "document.pdf"

    result = FileConverterService().convert(source, output, "PDF")

    assert result == output
    assert output.stat().st_size > 0


def test_mkv_to_mp3_with_ffmpeg(tmp_path: Path) -> None:
    ffmpeg = find_ffmpeg()
    assert ffmpeg is not None
    import subprocess

    source = tmp_path / "video.mkv"
    subprocess.run(
        [ffmpeg, "-y", "-f", "lavfi", "-i", "sine=frequency=330:duration=1", "-c:a", "aac", str(source)],
        capture_output=True,
        check=True,
    )
    output = tmp_path / "video.mp3"

    result = FileConverterService().convert(source, output, "MP3")

    assert result == output
    assert output.stat().st_size > 0


def test_existing_output_requires_confirmation_at_service(tmp_path: Path) -> None:
    source = tmp_path / "note.txt"
    source.write_text("hello", encoding="utf-8")
    output = tmp_path / "note.html"
    output.write_text("existing", encoding="utf-8")

    with pytest.raises(FileExistsError):
        FileConverterService().convert(source, output, "HTML")


def test_missing_source(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        FileConverterService().convert(tmp_path / "missing.txt", tmp_path / "missing.pdf", "PDF")


def test_ffmpeg_is_available_on_test_system() -> None:
    assert find_ffmpeg() is not None


def test_libreoffice_is_available_on_test_system() -> None:
    assert find_libreoffice() is not None


def test_audio_conversion_with_ffmpeg(tmp_path: Path) -> None:
    from shutil import which
    import subprocess

    ffmpeg = find_ffmpeg()
    assert ffmpeg is not None
    source = tmp_path / "tone.wav"
    subprocess.run(
        [ffmpeg, "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", str(source)],
        capture_output=True,
        check=True,
    )

    output = tmp_path / "tone.mp3"
    result = FileConverterService().convert(source, output, "MP3")

    assert result == output
    assert output.stat().st_size > 0


def test_unsupported_conversion_is_rejected(tmp_path: Path) -> None:
    source = tmp_path / "note.txt"
    source.write_text("hello", encoding="utf-8")

    with pytest.raises(UnsupportedConversionError):
        FileConverterService().convert(source, tmp_path / "note.mp4", "MP4")
