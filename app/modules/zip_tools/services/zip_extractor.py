from __future__ import annotations

import os
import shutil
import uuid
import zipfile
from collections.abc import Callable
from pathlib import Path, PurePosixPath

import pyzipper


class UnsafeArchiveError(ValueError):
    pass


class IncorrectPasswordError(ValueError):
    pass


class ZipExtractor:
    def extract(
        self,
        archive_path: str | Path,
        destination: str | Path,
        password: str | None = None,
        overwrite: bool = False,
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> Path:
        archive = Path(archive_path).expanduser().resolve()
        destination = Path(destination).expanduser().resolve()

        if not archive.is_file():
            raise FileNotFoundError(f"ZIP archive does not exist: {archive}")
        if not zipfile.is_zipfile(archive):
            raise zipfile.BadZipFile("The selected file is not a valid ZIP archive.")

        root = destination.resolve()
        root.parent.mkdir(parents=True, exist_ok=True)

        staging = root.parent / f".{root.name}.extract-{uuid.uuid4().hex[:8]}"
        staging.mkdir(parents=True, exist_ok=False)

        try:
            with pyzipper.AESZipFile(archive, "r") as zip_file:
                if password:
                    zip_file.setpassword(password.encode("utf-8"))

                members = zip_file.infolist()
                seen: set[str] = set()

                for info in members:
                    name = info.filename.replace("\\", "/")
                    pure_name = PurePosixPath(name)
                    if pure_name.is_absolute() or ".." in pure_name.parts:
                        raise UnsafeArchiveError(f"Unsafe archive path blocked: {info.filename}")

                    normalized = "/".join(part for part in pure_name.parts if part not in ("", "."))
                    if not normalized:
                        continue
                    if normalized in seen:
                        raise ValueError(f"Duplicate archive entry: {normalized}")
                    seen.add(normalized)

                    target = (staging / Path(*PurePosixPath(normalized).parts)).resolve()
                    try:
                        target.relative_to(staging.resolve())
                    except ValueError as exc:
                        raise UnsafeArchiveError(f"Unsafe archive path blocked: {info.filename}") from exc

                    mode = info.external_attr >> 16
                    if mode and (mode & 0xA000) == 0xA000:
                        raise UnsafeArchiveError(f"Symbolic link blocked: {info.filename}")

                    if target.exists() and not overwrite:
                        raise FileExistsError(f"The destination already contains: {normalized}")

                total = len(members)
                for index, info in enumerate(members, start=1):
                    if cancelled and cancelled():
                        raise InterruptedError("Extraction was cancelled.")

                    name = info.filename.replace("\\", "/")
                    pure_name = PurePosixPath(name)
                    normalized = "/".join(part for part in pure_name.parts if part not in ("", "."))
                    if not normalized:
                        continue

                    target = staging / Path(*PurePosixPath(normalized).parts)
                    if info.is_dir() or name.endswith("/"):
                        target.mkdir(parents=True, exist_ok=True)
                    else:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        with zip_file.open(info, "r") as source, open(target, "wb") as output:
                            shutil.copyfileobj(source, output, 1024 * 1024)

                    percent = int((index + 1) * 100 / max(total, 1))
                    if progress:
                        progress(min(percent, 99), f"Extracting {normalized}")

            if cancelled and cancelled():
                raise InterruptedError("Extraction was cancelled.")

            if root.exists():
                if not overwrite:
                    raise FileExistsError(f"The destination already exists: {root}")
                for staged_item in staging.iterdir():
                    target = root / staged_item.name
                    if staged_item.is_dir():
                        if target.exists() and not target.is_dir():
                            raise FileExistsError(f"Cannot merge directory over file: {target}")
                        shutil.copytree(staged_item, target, dirs_exist_ok=True)
                    else:
                        if target.exists() and target.is_dir():
                            raise FileExistsError(f"Cannot replace directory with file: {target}")
                        shutil.copy2(staged_item, target)
                shutil.rmtree(staging)
            else:
                os.replace(staging, root)

            if progress:
                progress(100, "Extraction completed successfully")
            return root
        except RuntimeError as exc:
            if "password" in str(exc).lower() or "bad password" in str(exc).lower():
                raise IncorrectPasswordError("The archive password is incorrect or missing.") from exc
            raise
        except (zipfile.BadZipFile, pyzipper.BadZipFile) as exc:
            raise zipfile.BadZipFile("The ZIP archive is invalid or corrupted.") from exc
        finally:
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
