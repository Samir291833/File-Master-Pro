from __future__ import annotations

import shutil
from pathlib import Path


LIBREOFFICE_CANDIDATES = (
    Path(r"C:\Program Files\LibreOffice\program\soffice.exe"),
    Path(r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"),
)

FFMPEG_CANDIDATES = (
    Path(r"C:\Users\Samir\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.1-full_build\bin\ffmpeg.exe"),
)


def find_executable(name: str, candidates: tuple[Path, ...] = ()) -> str | None:
    path = shutil.which(name)
    if path:
        return path
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def find_ffmpeg() -> str | None:
    return find_executable("ffmpeg", FFMPEG_CANDIDATES)


def find_libreoffice() -> str | None:
    return find_executable("soffice", LIBREOFFICE_CANDIDATES)
