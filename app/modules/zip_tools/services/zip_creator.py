from __future__ import annotations

import os
import zipfile
from collections.abc import Callable
from pathlib import Path

import pyzipper


COMPRESSION_MAP = {
    "Low": zipfile.ZIP_STORED,
    "Medium": zipfile.ZIP_DEFLATED,
    "High": zipfile.ZIP_DEFLATED,
}

COMPRESSION_LEVEL = {"Low": 1, "Medium": 6, "High": 9}


class ZipCreator:
    def create(
        self,
        selected_paths: list[str | Path],
        output_path: str | Path,
        compression: str,
        password: str | None = None,
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> Path:
        if not selected_paths:
            raise ValueError("No files or folders were selected.")
        if compression not in COMPRESSION_MAP:
            raise ValueError("Unsupported compression level.")

        output = Path(output_path).expanduser().resolve()
        if not output.name.lower().endswith(".zip"):
            output = output.with_name(output.name + ".zip")
        if output.exists():
            raise FileExistsError(f"The archive already exists: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)

        entries: list[tuple[Path, str, bool]] = []
        seen_names: set[str] = set()
        for raw_path in selected_paths:
            source = Path(raw_path).expanduser().resolve()
            if not source.exists():
                raise FileNotFoundError(f"Source no longer exists: {source}")

            if source.is_file():
                name = source.name
                if name not in seen_names:
                    entries.append((source, name, False))
                    seen_names.add(name)
            elif source.is_dir():
                folder_name = source.name
                if folder_name in seen_names:
                    raise ValueError(f"Duplicate archive folder name: {folder_name}")
                entries.append((source, folder_name, True))
                seen_names.add(folder_name)
                for child in source.rglob("*"):
                    if child.is_symlink():
                        raise ValueError(f"Symbolic links are not supported: {child}")
                    if child.is_file():
                        relative = child.relative_to(source).as_posix()
                        archive_name = f"{folder_name}/{relative}"
                        entries.append((child, archive_name, False))
            else:
                raise ValueError(f"Unsupported source item: {source}")

        temporary = output.with_name(output.name + ".tmp")
        if temporary.exists():
            temporary.unlink()

        archive_type = pyzipper.AESZipFile if password else zipfile.ZipFile
        try:
            with archive_type(
                temporary,
                "w",
                compression=COMPRESSION_MAP[compression],
                compresslevel=COMPRESSION_LEVEL[compression],
            ) as archive:
                if password:
                    archive.setpassword(password.encode("utf-8"))
                    archive.setencryption(pyzipper.WZ_AES, nbits=256)

                total = len(entries)
                for index, (source, archive_name, is_directory) in enumerate(entries, start=1):
                    if cancelled and cancelled():
                        raise InterruptedError("Archive creation was cancelled.")
                    if is_directory:
                        archive.writestr(archive_name.rstrip("/") + "/", "")
                    else:
                        archive.write(source, arcname=archive_name)
                    percent = int(index * 100 / max(total, 1))
                    if progress:
                        progress(percent, f"Adding {source.name}")

            if cancelled and cancelled():
                raise InterruptedError("Archive creation was cancelled.")
            os.replace(temporary, output)
            if progress:
                progress(100, "Archive created successfully")
            return output
        except Exception:
            if temporary.exists():
                temporary.unlink()
            raise
