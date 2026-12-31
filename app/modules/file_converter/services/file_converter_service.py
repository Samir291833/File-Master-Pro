from __future__ import annotations

import os
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from bs4 import BeautifulSoup
import pymupdf
from PIL import Image
from pypdf import PdfReader
from docx import Document

from app.modules.file_converter.services.conversion_tools import find_ffmpeg, find_libreoffice


DOCUMENT_EXTENSIONS = {".doc", ".docx", ".odt", ".rtf", ".txt", ".html", ".htm"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".gif", ".webp", ".ico", ".ppm", ".pdf"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".flac", ".aac", ".m4a", ".ogg", ".opus"}
VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".mpg", ".mpeg"}

DOCUMENT_OUTPUTS = ["PDF", "DOCX", "DOC", "ODT", "RTF", "TXT", "HTML"]
IMAGE_OUTPUTS = ["PNG", "JPG", "JPEG", "BMP", "TIFF", "GIF", "WEBP", "ICO", "PPM", "PDF"]
AUDIO_OUTPUTS = ["MP3", "WAV", "FLAC", "AAC", "M4A", "OGG", "OPUS"]
VIDEO_OUTPUTS = ["MP4", "MKV", "AVI", "MOV", "WEBM", "MPG", "GIF", "MP3", "WAV"]


class UnsupportedConversionError(ValueError):
    pass


class ExternalToolError(RuntimeError):
    pass


class FileConverterService:
    def detect_format(self, input_path: str | Path) -> str:
        suffix = Path(input_path).suffix.lower()
        if suffix not in DOCUMENT_EXTENSIONS | IMAGE_EXTENSIONS | AUDIO_EXTENSIONS | VIDEO_EXTENSIONS:
            raise UnsupportedConversionError(f"Unsupported input format: {suffix or 'unknown'}")
        return suffix.lstrip(".").upper()

    def compatible_outputs(self, input_path: str | Path) -> list[str]:
        suffix = Path(input_path).suffix.lower()
        if suffix in DOCUMENT_EXTENSIONS:
            return [item for item in DOCUMENT_OUTPUTS if item.lower() != suffix.lstrip(".")]
        if suffix in IMAGE_EXTENSIONS:
            if suffix == ".pdf":
                return ["PNG", "JPG", "TXT"]
            return [item for item in IMAGE_OUTPUTS if item.lower() not in {suffix.lstrip(".").replace("jpeg", "jpg"), "jpeg"}]
        if suffix in AUDIO_EXTENSIONS:
            return [item for item in AUDIO_OUTPUTS if item.lower() != suffix.lstrip(".")]
        if suffix in VIDEO_EXTENSIONS:
            return [item for item in VIDEO_OUTPUTS if item.lower() != suffix.lstrip(".")]
        raise UnsupportedConversionError(f"Unsupported input format: {suffix or 'unknown'}")

    def convert(
        self,
        input_path: str | Path,
        output_path: str | Path,
        output_format: str,
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> Path:
        source = Path(input_path).expanduser().resolve()
        output = Path(output_path).expanduser().resolve()
        if not source.is_file():
            raise FileNotFoundError(f"Input file does not exist: {source}")

        output_format = output_format.upper().lstrip(".")
        if output_format not in supported_outputs_for(source):
            raise UnsupportedConversionError(f"Cannot convert {source.suffix.lower()} to {output_format}")
        if output.exists():
            raise FileExistsError(f"The destination already exists: {output}")

        if not output.name.lower().endswith("." + output_format.lower().replace("jpeg", "jpg")):
            output = output.with_name(output.name + "." + output_format.lower())
        if output.exists():
            raise FileExistsError(f"The destination already exists: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)

        temporary = output.with_name(output.name + ".tmp")
        if progress:
            progress(5, "Preparing conversion")

        try:
            suffix = source.suffix.lower()
            if suffix in IMAGE_EXTENSIONS:
                self._convert_image(source, output, output_format, progress)
            elif suffix in DOCUMENT_EXTENSIONS:
                self._convert_document(source, output, output_format, progress)
            elif suffix in AUDIO_EXTENSIONS:
                self._convert_media(source, output, output_format, progress, audio_only=True)
            elif suffix in VIDEO_EXTENSIONS:
                self._convert_media(source, output, output_format, progress, audio_only=output_format in {"MP3", "WAV"})
            else:
                raise UnsupportedConversionError(f"Unsupported input format: {suffix}")

            if cancelled and cancelled():
                if output.exists():
                    output.unlink()
                raise InterruptedError("Conversion was cancelled.")
            if progress:
                progress(100, "Conversion completed successfully")
            return output
        except Exception:
            if temporary.exists():
                temporary.unlink()
            if output.exists() and output.stat().st_size == 0:
                output.unlink()
            raise

    def _convert_image(self, source: Path, output: Path, output_format: str, progress: Callable[[int, str], None] | None) -> None:
        if source.suffix.lower() == ".pdf":
            if output_format not in {"PNG", "JPG", "TXT"}:
                raise UnsupportedConversionError("PDF image conversion supports PNG, JPG, or TXT.")
            if progress:
                progress(20, "Reading PDF")
            reader = PdfReader(str(source))
            if output_format == "TXT":
                text = "\n".join((page.extract_text() or "") for page in reader.pages)
                output.write_text(text, encoding="utf-8")
            else:
                document = pymupdf.open(str(source))
                if document.page_count == 0:
                    document.close()
                    raise UnsupportedConversionError("The PDF contains no pages.")
                pixmap = document.load_page(0).get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
                pixmap.save(str(output))
                document.close()
            return

        if progress:
            progress(20, "Opening image")
        with Image.open(source) as image:
            if getattr(image, "n_frames", 1) > 1 and output_format in {"PNG", "JPG", "JPEG", "PDF"}:
                frames = []
                for frame_index in range(image.n_frames):
                    image.seek(frame_index)
                    frames.append(image.convert("RGBA" if output_format == "PNG" else "RGB"))
                if progress:
                    progress(60, "Preparing image frames")
                if output_format == "PDF":
                    frames[0].save(output, save_all=True, append_images=frames[1:], format="PDF")
                else:
                    output_format_name = "JPEG" if output_format in {"JPG", "JPEG"} else output_format
                    frames[0].save(output, save_all=True, append_images=frames[1:], format=output_format_name)
            else:
                converted = image.convert("RGB") if output_format in {"JPG", "JPEG", "PDF"} else image
                if progress:
                    progress(60, "Saving converted image")
                output_format_name = "JPEG" if output_format in {"JPG", "JPEG"} else "TIFF" if output_format == "TIFF" else output_format
                converted.save(output, format=output_format_name)

    def _convert_document(self, source: Path, output: Path, output_format: str, progress: Callable[[int, str], None] | None) -> None:
        suffix = source.suffix.lower()
        if suffix == ".txt" and output_format == "PDF":
            from reportlab.lib.pagesizes import letter
            from reportlab.pdfgen import canvas
            if progress:
                progress(30, "Creating PDF")
            pdf = canvas.Canvas(str(output), pagesize=letter)
            for line in source.read_text(encoding="utf-8", errors="replace").splitlines() or [""]:
                pdf.drawString(72, 750, line[:120])
                pdf.showPage()
            pdf.save()
            return

        if suffix == ".pdf" and output_format == "TXT":
            reader = PdfReader(str(source))
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
            output.write_text(text, encoding="utf-8")
            return

        if suffix == ".txt" and output_format == "HTML":
            text = source.read_text(encoding="utf-8", errors="replace")
            output.write_text(f"<!doctype html><html><body><pre>{text}</pre></body></html>", encoding="utf-8")
            return

        if suffix in {".html", ".htm"} and output_format == "TXT":
            soup = BeautifulSoup(source.read_text(encoding="utf-8", errors="replace"), "html.parser")
            output.write_text(soup.get_text("\n"), encoding="utf-8")
            return

        if suffix == ".txt" and output_format == "DOCX":
            document = Document()
            for line in source.read_text(encoding="utf-8", errors="replace").splitlines():
                document.add_paragraph(line)
            document.save(output)
            return

        libreoffice = find_libreoffice()
        if not libreoffice:
            raise ExternalToolError("LibreOffice was not found. Install LibreOffice or add soffice.exe to PATH.")

        if progress:
            progress(25, "Starting LibreOffice")
        profile = tempfile.TemporaryDirectory(prefix="fmp-convert-")
        try:
            profile_path = Path(profile.name)
            convert_to = "pdf:writer_pdf_Export" if output_format == "PDF" else output_format.lower()
            command = [
                libreoffice,
                "--headless",
                f"-env:UserInstallation={profile_path.as_uri()}",
                "--convert-to",
                convert_to,
                "--outdir",
                str(output.parent),
                str(source),
            ]
            completed = subprocess.run(command, capture_output=True, text=True, timeout=300)
            if completed.returncode != 0:
                raise ExternalToolError(completed.stderr.strip() or "LibreOffice conversion failed.")

            generated = output.parent / (source.stem + "." + output_format.lower())
            if generated != output:
                if generated.exists():
                    os.replace(generated, output)
            if not output.exists():
                raise ExternalToolError("LibreOffice did not create the requested output file.")
        finally:
            profile.cleanup()

    def _convert_media(self, source: Path, output: Path, output_format: str, progress: Callable[[int, str], None] | None, audio_only: bool = False) -> None:
        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            raise ExternalToolError("FFmpeg was not found. Install FFmpeg or add ffmpeg.exe to PATH.")
        if progress:
            progress(20, "Starting FFmpeg")

        command = [ffmpeg, "-y", "-i", str(source)]
        if audio_only:
            command.extend(["-vn", "-b:a", "192k"])
        elif output_format == "GIF":
            command.extend(["-vf", "fps=12,scale=640:-1:flags=lanczos", "-loop", "0"])
        else:
            command.extend(["-map_metadata", "0", "-movflags", "+faststart"] if output_format == "MP4" else ["-map_metadata", "0"])
        command.append(str(output))

        process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        _, stderr = process.communicate()
        if process.returncode != 0:
            raise ExternalToolError(stderr.strip().splitlines()[-1] if stderr.strip() else "FFmpeg conversion failed.")


def supported_outputs_for(source: Path) -> set[str]:
    service = FileConverterService()
    return set(service.compatible_outputs(source))
