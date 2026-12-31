from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np
import pymupdf
import pytesseract
from PIL import Image
from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.modules.ocr.services.ocr_engine import configure_tesseract_environment


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
PDF_EXTENSION = ".pdf"


class UnsupportedOCRInputError(ValueError):
    pass


class OCRService:
    def extract_text(
        self,
        input_path: str | Path,
        language: str = "eng",
        automatic_language: bool = False,
        preprocess: bool = False,
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> str:
        source = Path(input_path).expanduser().resolve()
        if not source.is_file():
            raise FileNotFoundError(f"OCR input does not exist: {source}")

        executable = configure_tesseract_environment()
        pytesseract.pytesseract.tesseract_cmd = executable

        suffix = source.suffix.lower()
        if suffix in IMAGE_EXTENSIONS:
            with Image.open(source) as image:
                prepared = self._prepare_image(image, preprocess)
                selected_language = self._select_language(prepared, language, automatic_language)
                if progress:
                    progress(50, f"Recognizing text ({selected_language})")
                if cancelled and cancelled():
                    raise InterruptedError("OCR was cancelled.")
                text = pytesseract.image_to_string(prepared, lang=selected_language)
                if progress:
                    progress(100, "Text extraction completed")
                return text.strip()

        if suffix == PDF_EXTENSION:
            document = pymupdf.open(str(source))
            try:
                total = document.page_count
                extracted: list[str] = []
                for page_index in range(total):
                    if cancelled and cancelled():
                        raise InterruptedError("OCR was cancelled.")
                    page = document.load_page(page_index)
                    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
                    image = Image.frombytes("RGB", [pixmap.width, pixmap.height], pixmap.samples)
                    prepared = self._prepare_image(image, preprocess)
                    selected_language = self._select_language(prepared, language, automatic_language)
                    text = pytesseract.image_to_string(prepared, lang=selected_language)
                    extracted.append(text.strip())
                    percent = int(((page_index + 1) * 100) / max(total, 1))
                    if progress:
                        progress(percent, f"Recognizing PDF page {page_index + 1} of {total}")
                return "\n\n".join(extracted).strip()
            finally:
                document.close()

        raise UnsupportedOCRInputError(f"Unsupported OCR input format: {suffix or 'unknown'}")

    @staticmethod
    def _prepare_image(image: Image.Image, preprocess: bool) -> Image.Image:
        if not preprocess:
            return image

        array = cv2.cvtColor(np.array(image.convert("RGB")), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(array, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
        gray = cv2.fastNlMeansDenoising(gray, h=10)
        threshold = cv2.adaptiveThreshold(
            gray,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            31,
            11,
        )
        return Image.fromarray(threshold)

    @staticmethod
    def _select_language(image: Image.Image, requested: str, automatic: bool) -> str:
        if not automatic:
            return requested

        text_hint = pytesseract.image_to_string(image, lang="eng")[:2000]
        if any("\u3040" <= char <= "\u30ff" or "\u4e00" <= char <= "\u9fff" for char in text_hint):
            return "jpn"

        lowered = text_hint.lower()
        if any(char in lowered for char in ("ä", "ö", "ü", "ß")) or any(word in lowered for word in ("der ", "die ", "das ")):
            return "deu"
        if any(char in lowered for char in ("ñ", "¿", "¡", "á", "é", "í", "ó", "ú")) or any(word in lowered for word in (" el ", " la ", " los ", " una ")):
            return "spa"
        if any(char in lowered for char in ("à", "â", "ç", "é", "è", "ê", "î", "ô", "ù", "û")) or any(word in lowered for word in (" le ", " la ", " les ", " une ")):
            return "fra"
        return "eng"

    def save_text(self, text: str, output_path: str | Path, output_format: str) -> Path:
        output = Path(output_path).expanduser().resolve()
        output_format = output_format.upper().lstrip(".")
        if not text:
            raise ValueError("No text was extracted to save.")
        if output.exists():
            raise FileExistsError(f"The output file already exists: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)

        if output_format == "TXT":
            output.write_text(text, encoding="utf-8")
        elif output_format == "DOCX":
            document = Document()
            for paragraph in text.split("\n"):
                document.add_paragraph(paragraph)
            document.save(output)
        elif output_format == "PDF":
            pdf = canvas.Canvas(str(output), pagesize=letter)
            width, height = letter
            y = height - 72
            for line in text.split("\n"):
                for chunk in (line[i:i + 100] for i in range(0, len(line), 100)):
                    pdf.drawString(72, y, chunk[:100])
                    y -= 14
                    if y < 72:
                        pdf.showPage()
                        y = height - 72
                if not line:
                    y -= 14
            pdf.save()
        else:
            raise UnsupportedOCRInputError(f"Unsupported OCR output format: {output_format}")

        return output
