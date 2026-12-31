from __future__ import annotations

import os
import shutil
from pathlib import Path


TESSERACT_CANDIDATES = (
    Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
    Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
)

LOCAL_TESSDATA = Path(__file__).resolve().parents[4] / ".venv" / "tessdata"


class TesseractNotFoundError(RuntimeError):
    pass


def find_tesseract() -> str:
    path = shutil.which("tesseract")
    if path:
        return path
    for candidate in TESSERACT_CANDIDATES:
        if candidate.is_file():
            return str(candidate)
    raise TesseractNotFoundError(
        "Tesseract OCR was not found. Install Tesseract-OCR and restart the application."
    )


def find_tessdata() -> str:
    candidates = (
        LOCAL_TESSDATA,
        Path(r"C:\Program Files\Tesseract-OCR\tessdata"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR\tessdata"),
    )
    for candidate in candidates:
        if candidate.is_dir():
            return str(candidate)
    return ""


def configure_tesseract_environment() -> str:
    executable = find_tesseract()
    tessdata = find_tessdata()
    if tessdata:
        os.environ["TESSDATA_PREFIX"] = tessdata
    return executable


def available_languages() -> list[str]:
    tessdata = find_tessdata()
    if not tessdata:
        return ["eng"]
    names = {
        data.name.removesuffix(".traineddata")
        for data in Path(tessdata).glob("*.traineddata")
        if data.name != "osd.traineddata"
    }
    supported = {
        "eng": "English",
        "spa": "Spanish",
        "fra": "French",
        "deu": "German",
        "jpn": "Japanese",
    }
    return [code for code in ("eng", "spa", "fra", "deu", "jpn") if code in names]
