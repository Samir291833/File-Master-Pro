from __future__ import annotations

import csv
import hashlib
import os
import shutil
import time
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from send2trash import send2trash


TEMPORARY_SUFFIXES = {
    ".tmp", ".temp", ".bak", ".old", ".cache", ".part", ".dmp", ".log",
}
TEMPORARY_NAMES = {"thumbs.db", "desktop.ini", "~$", ".ds_store"}


@dataclass
class CleanerItem:
    path: Path
    category: str
    size: int
    modified: float


@dataclass
class ScanReport:
    items: list[CleanerItem] = field(default_factory=list)
    empty_directories: list[Path] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


@dataclass
class CleanReport:
    processed: int = 0
    successful: int = 0
    failed: int = 0
    recovered_bytes: int = 0
    errors: list[str] = field(default_factory=list)
    output_directory: Path | None = None


class FileCleanerService:
    def scan(
        self,
        source_directory: str | Path,
        temporary_files: bool,
        duplicate_files: bool,
        older_than_days: int | None,
        larger_than_mb: float | None,
        empty_directories: bool,
        custom_patterns: str = "",
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> ScanReport:
        source = Path(source_directory).expanduser().resolve()
        if not source.exists():
            raise FileNotFoundError(f"Source directory does not exist: {source}")
        if not source.is_dir():
            raise NotADirectoryError(f"Selected source is not a directory: {source}")

        report = ScanReport()
        files = [path for path in source.rglob("*") if path.is_file()]
        hashes: dict[str, list[Path]] = defaultdict(list)

        for index, file_path in enumerate(files, start=1):
            if cancelled and cancelled():
                raise InterruptedError("File cleaning scan was cancelled.")
            categories: set[str] = set()

            try:
                stat = file_path.stat()
                size = stat.st_size
                modified = stat.st_mtime

                if temporary_files and self._is_temporary(file_path, custom_patterns):
                    categories.add("Temporary")

                if older_than_days is not None and older_than_days >= 0:
                    cutoff = time.time() - (older_than_days * 86400)
                    if modified < cutoff:
                        categories.add("Older")

                if larger_than_mb is not None and larger_than_mb >= 0:
                    if size > larger_than_mb * 1024 * 1024:
                        categories.add("Large")

                if duplicate_files:
                    digest = self._sha256(file_path)
                    hashes[digest].append(file_path)
            except Exception as exc:
                report.errors.append(f"{file_path}: {exc}")

            for category in categories:
                report.items.append(CleanerItem(file_path, category, size, modified))

            if progress:
                percent = int((index * 80) / max(len(files), 1))
                progress(min(percent, 80), f"Scanning {file_path.name}")

        if duplicate_files:
            for duplicate_group in hashes.values():
                if len(duplicate_group) > 1:
                    for file_path in duplicate_group:
                        stat = file_path.stat()
                        report.items.append(CleanerItem(file_path, "Duplicate", stat.st_size, stat.st_mtime))

        if empty_directories:
            directories = sorted((path for path in source.rglob("*") if path.is_dir()), key=lambda path: len(path.parts), reverse=True)
            for directory in directories:
                if cancelled and cancelled():
                    raise InterruptedError("File cleaning scan was cancelled.")
                try:
                    if not any(directory.iterdir()):
                        report.empty_directories.append(directory)
                except Exception as exc:
                    report.errors.append(f"{directory}: {exc}")

        if progress:
            progress(100, "Scan completed")
        return report

    @staticmethod
    def _sha256(file_path: Path) -> str:
        digest = hashlib.sha256()
        with file_path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _is_temporary(file_path: Path, custom_patterns: str) -> bool:
        name = file_path.name.lower()
        if file_path.suffix.lower() in TEMPORARY_SUFFIXES:
            return True
        if name in TEMPORARY_NAMES:
            return True
        if name.startswith("~$"):
            return True

        for pattern in (item.strip().lower() for item in custom_patterns.split(",") if item.strip()):
            if pattern.startswith("*"):
                pattern = pattern[1:]
            if pattern in name:
                return True
        return False

    def clean_selected(
        self,
        source_directory: str | Path,
        items: Iterable[CleanerItem],
        separate_folder: bool,
        destination_directory: str | Path | None = None,
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> CleanReport:
        source = Path(source_directory).expanduser().resolve()
        if not source.is_dir():
            raise NotADirectoryError(f"Selected source is not a directory: {source}")

        selected = list({item.path.resolve(): item for item in items}.values())
        report = CleanReport(processed=len(selected))

        if separate_folder:
            if destination_directory is None:
                raise ValueError("A destination folder is required for separate-folder mode.")
            destination = Path(destination_directory).expanduser().resolve()
            destination.mkdir(parents=True, exist_ok=True)
            output = destination / f"{source.name}_retained"
            if output.exists():
                raise FileExistsError(f"The retained-files folder already exists: {output}")

            staging = destination / f".{source.name}_retained-{os.getpid()}"
            staging.mkdir(parents=True, exist_ok=False)
            try:
                all_files = [path for path in source.rglob("*") if path.is_file()]
                selected_paths = {item.path.resolve() for item in selected}
                retained = [path for path in all_files if path.resolve() not in selected_paths]
                for index, file_path in enumerate(retained, start=1):
                    if cancelled and cancelled():
                        raise InterruptedError("File cleaning was cancelled.")
                    relative = file_path.relative_to(source)
                    target = staging / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(file_path, target)
                    report.successful += 1
                    if progress:
                        progress(int((index * 100) / max(len(retained), 1)), f"Copying {file_path.name}")
                os.replace(staging, output)
                report.output_directory = output
            except Exception:
                if staging.exists():
                    shutil.rmtree(staging, ignore_errors=True)
                raise
            return report

        for index, item in enumerate(selected, start=1):
            if cancelled and cancelled():
                raise InterruptedError("File cleaning was cancelled.")
            try:
                if not item.path.exists():
                    raise FileNotFoundError(str(item.path))
                send2trash(str(item.path))
                report.successful += 1
                report.recovered_bytes += item.size
            except Exception as exc:
                report.failed += 1
                report.errors.append(f"{item.path}: {exc}")
            if progress:
                progress(int((index * 100) / max(len(selected), 1)), f"Cleaning {item.path.name}")
        return report

    def export_csv(self, report: ScanReport, output_path: str | Path) -> Path:
        output = Path(output_path).expanduser().resolve()
        if output.exists():
            raise FileExistsError(f"The CSV export already exists: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["Category", "Name", "Full Path", "Type", "Size", "Modified"])
            for item in report.items:
                writer.writerow([
                    item.category,
                    item.path.name,
                    str(item.path),
                    item.path.suffix.lower() or "File",
                    item.size,
                    item.modified,
                ])
            for directory in report.empty_directories:
                writer.writerow(["Empty Directory", directory.name, str(directory), "Directory", 0, ""])
        return output
