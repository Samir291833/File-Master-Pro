from __future__ import annotations

import os
import shutil
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


SORT_METHODS = ("File type or extension", "Date modified", "First letter of filename")


@dataclass
class SortReport:
    processed: int = 0
    organized: int = 0
    failed: int = 0
    errors: list[str] = field(default_factory=list)
    output: Path | None = None


class FileSorterService:
    def sort_directory(
        self,
        source_directory: str | Path,
        sorting_method: str,
        create_category_folders: bool,
        move_files: bool,
        destination_directory: str | Path | None = None,
        overwrite: bool = False,
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> SortReport:
        source = Path(source_directory).expanduser().resolve()
        if not source.exists():
            raise FileNotFoundError(f"Source directory does not exist: {source}")
        if not source.is_dir():
            raise NotADirectoryError(f"Selected source is not a directory: {source}")
        if sorting_method not in SORT_METHODS:
            raise ValueError("Unsupported sorting method.")

        report = SortReport()
        working_root = source

        if not move_files:
            if destination_directory is None:
                raise ValueError("A destination folder is required in copy mode.")
            destination = Path(destination_directory).expanduser().resolve()
            destination.mkdir(parents=True, exist_ok=True)

            try:
                source.relative_to(destination)
                if destination != source:
                    raise ValueError("The copy destination cannot contain the source directory.")
            except ValueError:
                pass

            try:
                destination.relative_to(source)
                raise ValueError("The copy destination cannot be inside the source directory.")
            except ValueError as exc:
                if str(exc).startswith("The copy destination"):
                    raise

            output = destination / source.name
            if output.exists():
                if not overwrite:
                    raise FileExistsError(f"The copy destination already exists: {output}")
                shutil.rmtree(output)

            staging = destination / f".{source.name}.sort-{uuid.uuid4().hex[:8]}"
            try:
                if progress:
                    progress(5, "Copying source directory")
                shutil.copytree(source, staging)
                if cancelled and cancelled():
                    raise InterruptedError("File sorting was cancelled.")
                os.replace(staging, output)
                working_root = output
                report.output = output
            except Exception:
                if staging.exists():
                    shutil.rmtree(staging, ignore_errors=True)
                raise

        report = self._organize(
            working_root,
            sorting_method,
            create_category_folders,
            move_files,
            report,
            progress,
            cancelled,
        )
        report.output = working_root if report.output is None else report.output
        return report

    def _organize(
        self,
        root: Path,
        sorting_method: str,
        create_category_folders: bool,
        move_files: bool,
        report: SortReport,
        progress: Callable[[int, str], None] | None,
        cancelled: Callable[[], bool] | None,
    ) -> SortReport:
        if progress:
            progress(10, "Scanning files")

        files = [path for path in root.rglob("*") if path.is_file()]
        report.processed = len(files)
        if not create_category_folders:
            if progress:
                progress(100, "Files organized without category folders")
            report.organized = len(files)
            return report

        for index, file_path in enumerate(files, start=1):
            if cancelled and cancelled():
                raise InterruptedError("File sorting was cancelled.")
            try:
                category = self._category_for(file_path, sorting_method)
                category_directory = root / category
                category_directory.mkdir(parents=True, exist_ok=True)

                target = category_directory / file_path.name
                if target == file_path:
                    report.organized += 1
                elif target.exists():
                    target = self._unique_target(target)
                    os.replace(file_path, target)
                    report.organized += 1
                else:
                    os.replace(file_path, target)
                    report.organized += 1
            except Exception as exc:
                report.failed += 1
                report.errors.append(f"{file_path}: {exc}")

            percent = 10 + int((index * 90) / max(len(files), 1))
            if progress:
                progress(min(percent, 100), f"Organizing {file_path.name}")

        if progress:
            progress(100, "Sorting completed")
        return report

    @staticmethod
    def _category_for(file_path: Path, sorting_method: str) -> str:
        if sorting_method == "File type or extension":
            suffix = file_path.suffix.lstrip(".").upper()
            return suffix if suffix else "OTHER"

        if sorting_method == "Date modified":
            timestamp = datetime.fromtimestamp(file_path.stat().st_mtime)
            return timestamp.strftime("%Y-%m")

        first = file_path.name[:1].upper()
        if first.isalpha():
            return first
        if first.isdigit():
            return "0-9"
        return "OTHER"

    @staticmethod
    def _unique_target(target: Path) -> Path:
        counter = 1
        candidate = target
        while candidate.exists():
            candidate = target.with_name(f"{target.stem} ({counter}){target.suffix}")
            counter += 1
        return candidate
