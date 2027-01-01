from __future__ import annotations

import os
import shutil
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import pikepdf
import pymupdf
from PIL import Image
from pypdf import PdfReader, PdfWriter


class InvalidPageRange(ValueError):
    pass


class PDFPasswordRequiredError(ValueError):
    pass


class PDFPasswordError(ValueError):
    pass


@dataclass(frozen=True)
class PDFInfo:
    page_count: int
    title: str
    author: str
    encrypted: bool


@dataclass(frozen=True)
class PDFOperationResult:
    output_path: Path
    output_size: int
    target_met: bool | None = None
    message: str = ""


def parse_page_ranges(value: str, page_count: int) -> list[list[int]]:
    """Parse one-based page expressions such as '1, 3-5' into zero-based lists."""
    if page_count < 1:
        raise ValueError("The PDF contains no pages.")
    if not value.strip():
        raise InvalidPageRange("Enter one or more page numbers or ranges, for example 1, 3-5.")

    parsed: list[list[int]] = []
    for token in value.split(","):
        token = token.strip()
        if not token:
            raise InvalidPageRange("Page ranges contain an empty entry.")
        if "-" in token:
            parts = token.split("-")
            if len(parts) != 2 or not all(part.strip().isdigit() for part in parts):
                raise InvalidPageRange(f"Invalid page range: {token}")
            first, last = (int(part.strip()) for part in parts)
            if first < 1 or last < first:
                raise InvalidPageRange(f"Invalid page range: {token}")
            if first > page_count:
                continue
            clipped_last = min(last, page_count)
            parsed.append(list(range(first - 1, clipped_last)))
        else:
            if not token.isdigit() or int(token) < 1:
                raise InvalidPageRange(f"Invalid page number: {token}")
            page_number = int(token)
            if page_number <= page_count:
                parsed.append([page_number - 1])
    return parsed


def _merge_overlapping_ranges(ranges: Sequence[Sequence[int]]) -> list[list[int]]:
    ordered = sorted((list(group) for group in ranges if group), key=lambda group: group[0])
    merged: list[list[int]] = []
    for group in ordered:
        if merged and group[0] <= merged[-1][-1]:
            merged[-1] = list(range(merged[-1][0], max(merged[-1][-1], group[-1]) + 1))
        else:
            merged.append(group)
    return merged


class PDFService:
    def inspect(self, source_path: str | Path, password: str | None = None) -> PDFInfo:
        source = Path(source_path).expanduser().resolve()
        reader = self._reader(source, password)
        metadata = reader.metadata or {}
        return PDFInfo(
            page_count=len(reader.pages),
            title=str(metadata.get("/Title", "") or ""),
            author=str(metadata.get("/Author", "") or ""),
            encrypted=bool(reader.is_encrypted),
        )

    def merge(
        self,
        sources: Sequence[str | Path],
        output_path: str | Path,
        password: str | None = None,
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
        overwrite: bool = False,
    ) -> PDFOperationResult:
        if len(sources) < 2:
            raise ValueError("Select at least two PDF files to merge.")
        writer = PdfWriter()
        encrypted_source = False
        for index, source_path in enumerate(sources, start=1):
            if cancelled and cancelled():
                raise InterruptedError("PDF merge was cancelled.")
            reader = self._reader(source_path, password)
            encrypted_source = encrypted_source or bool(reader.is_encrypted)
            writer.append(reader, import_outline=True)
            if progress:
                progress(int(index * 85 / len(sources)), f"Adding {Path(source_path).name}")
        self._copy_metadata(writer, self._reader(sources[0], password))
        if encrypted_source:
            self._encrypt_writer(writer, password)
        return self._write_writer(writer, output_path, progress, "Merged PDF saved", overwrite)

    def split(
        self,
        source_path: str | Path,
        ranges: str,
        output_directory: str | Path,
        password: str | None = None,
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> list[PDFOperationResult]:
        source = Path(source_path).expanduser().resolve()
        reader = self._reader(source, password)
        range_pages = _merge_overlapping_ranges(parse_page_ranges(ranges, len(reader.pages)))
        if not range_pages:
            raise InvalidPageRange("None of the requested ranges include existing pages.")

        output_dir = Path(output_directory).expanduser().resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
        used_pages = {page for pages in range_pages for page in pages}
        outputs: list[PDFOperationResult] = []
        total = len(range_pages) + bool(set(range(len(reader.pages))) - used_pages)

        planned_paths = []
        for pages in range_pages:
            planned_paths.append(output_dir / f"{source.stem}_pages_{pages[0] + 1}-{pages[-1] + 1}.pdf")
        remaining_pages = sorted(set(range(len(reader.pages))) - used_pages)
        if remaining_pages:
            planned_paths.append(output_dir / f"{source.stem}_remaining.pdf")
        conflicts = [path for path in planned_paths if path.exists()]
        if conflicts:
            raise FileExistsError(f"Split output already exists: {conflicts[0]}")

        try:
            for range_index, pages in enumerate(range_pages, start=1):
                if cancelled and cancelled():
                    raise InterruptedError("PDF split was cancelled.")
                writer = self._writer_for_pages(reader, pages)
                first = pages[0] + 1
                last = pages[-1] + 1
                output = output_dir / f"{source.stem}_pages_{first}-{last}.pdf"
                outputs.append(self._write_writer(writer, output, None, f"Created pages {first}-{last}"))
                if progress:
                    progress(int(range_index * 85 / max(total, 1)), f"Created pages {first}-{last}")

            if remaining_pages:
                if cancelled and cancelled():
                    raise InterruptedError("PDF split was cancelled.")
                writer = self._writer_for_pages(reader, remaining_pages)
                output = output_dir / f"{source.stem}_remaining.pdf"
                outputs.append(self._write_writer(writer, output, None, "Created remaining pages"))
        except Exception:
            for result in outputs:
                result.output_path.unlink(missing_ok=True)
            raise

        if progress:
            progress(100, "PDF split completed")
        return outputs

    def rotate(
        self,
        source_path: str | Path,
        pages_expression: str,
        degrees: int,
        output_path: str | Path,
        password: str | None = None,
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
        overwrite: bool = False,
    ) -> PDFOperationResult:
        if degrees not in {90, 180, 270}:
            raise ValueError("Rotation must be 90, 180, or 270 degrees.")
        reader = self._reader(source_path, password)
        selected = {page for group in parse_page_ranges(pages_expression, len(reader.pages)) for page in group}
        writer = self._writer_for_pages(reader, list(range(len(reader.pages))))
        for index in selected:
            writer.pages[index].rotate(degrees)
            if cancelled and cancelled():
                raise InterruptedError("PDF rotation was cancelled.")
            if progress:
                progress(int((index + 1) * 85 / max(len(reader.pages), 1)), f"Rotating page {index + 1}")
        if reader.is_encrypted:
            self._encrypt_writer(writer, password)
        return self._write_writer(writer, output_path, progress, "Rotated PDF saved", overwrite)

    def extract_pages(
        self,
        source_path: str | Path,
        pages_expression: str,
        output_path: str | Path,
        password: str | None = None,
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
        overwrite: bool = False,
    ) -> PDFOperationResult:
        reader = self._reader(source_path, password)
        selected = sorted({page for group in parse_page_ranges(pages_expression, len(reader.pages)) for page in group})
        if not selected:
            raise InvalidPageRange("None of the requested pages exist in this PDF.")
        if cancelled and cancelled():
            raise InterruptedError("PDF extraction was cancelled.")
        writer = self._writer_for_pages(reader, selected)
        if reader.is_encrypted:
            self._encrypt_writer(writer, password)
        if progress:
            progress(80, f"Writing {len(selected)} selected pages")
        return self._write_writer(writer, output_path, progress, "Selected pages saved", overwrite)

    def reorder_pages(
        self,
        source_path: str | Path,
        page_order: Sequence[int],
        output_path: str | Path,
        password: str | None = None,
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
        overwrite: bool = False,
    ) -> PDFOperationResult:
        reader = self._reader(source_path, password)
        expected = set(range(1, len(reader.pages) + 1))
        if len(page_order) != len(reader.pages) or set(page_order) != expected:
            raise ValueError("Reorder list must contain each page number exactly once.")
        writer = self._writer_for_pages(reader, [page - 1 for page in page_order])
        if reader.is_encrypted:
            self._encrypt_writer(writer, password)
        if cancelled and cancelled():
            raise InterruptedError("PDF reordering was cancelled.")
        return self._write_writer(writer, output_path, progress, "Reordered PDF saved", overwrite)

    def render_thumbnails(
        self,
        source_path: str | Path,
        password: str | None = None,
        max_dimension: int = 180,
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> list[tuple[int, bytes, float, float, int]]:
        source = Path(source_path).expanduser().resolve()
        document = pymupdf.open(str(source))
        if document.needs_pass and not document.authenticate(password or ""):
            document.close()
            raise PDFPasswordRequiredError("This PDF is password-protected. Enter its password and try again.")
        thumbnails: list[tuple[int, bytes, float, float, int]] = []
        try:
            count = document.page_count
            for index in range(count):
                if cancelled and cancelled():
                    raise InterruptedError("Thumbnail rendering was cancelled.")
                page = document.load_page(index)
                scale = min(max_dimension / max(page.rect.width, page.rect.height), 1.0)
                pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
                thumbnails.append((index + 1, pixmap.tobytes("png"), page.rect.width, page.rect.height, page.rotation))
                if progress:
                    progress(int((index + 1) * 100 / max(count, 1)), f"Rendering page {index + 1} of {count}")
        finally:
            document.close()
        return thumbnails

    def compress(
        self,
        source_path: str | Path,
        output_path: str | Path,
        target_mb: float,
        quality: str = "Balanced",
        password: str | None = None,
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
        overwrite: bool = False,
    ) -> PDFOperationResult:
        source = Path(source_path).expanduser().resolve()
        target = self._target_size(target_mb)
        if quality not in {"Lossless", "Balanced", "Smallest"}:
            raise ValueError("Choose Lossless, Balanced, or Smallest compression.")
        output = self._prepare_output(output_path, overwrite)
        temp_path = self._temporary_output(output)
        try:
            with pikepdf.open(source, password=password or "") as pdf:
                encrypted = pdf.is_encrypted
                encryption = None
                if encrypted and password:
                    encryption = pikepdf.Encryption(owner=password, user=password, R=6)
                pdf.save(
                    temp_path,
                    compress_streams=True,
                    recompress_flate=True,
                    object_stream_mode=pikepdf.ObjectStreamMode.generate,
                    encryption=encryption,
                )
            if cancelled and cancelled():
                raise InterruptedError("PDF compression was cancelled.")

            lossless_size = temp_path.stat().st_size
            if lossless_size <= target or quality == "Lossless":
                os.replace(temp_path, output)
                met = output.stat().st_size <= target
                message = "Lossless optimization completed. " + ("Target reached." if met else "Target could not be reached without quality loss.")
                return PDFOperationResult(output, output.stat().st_size, met, message)

            temp_path.unlink(missing_ok=True)
            if progress:
                progress(35, "Lossless optimization did not reach target; reducing page image resolution")
            result_size = self._raster_compress(source, temp_path, target, quality, password, progress, cancelled)
            os.replace(temp_path, output)
            met = result_size <= target
            message = "Pages were rasterized; text selection, links, forms, and vector content may not be preserved. "
            message += "Target reached." if met else "Smallest attempted output saved; target could not be reached."
            return PDFOperationResult(output, result_size, met, message)
        except pikepdf.PasswordError as exc:
            raise PDFPasswordError("The PDF password is incorrect or missing.") from exc
        finally:
            temp_path.unlink(missing_ok=True)

    def _raster_compress(
        self,
        source: Path,
        temp_path: Path,
        target_size: int,
        quality: str,
        password: str | None,
        progress: Callable[[int, str], None] | None,
        cancelled: Callable[[], bool] | None,
    ) -> int:
        start_dpi = {"Balanced": 150, "Smallest": 110}[quality]
        attempts = [(dpi, jpeg_quality) for dpi, jpeg_quality in ((start_dpi, 82), (start_dpi - 30, 75), (72, 65))]
        best_path = temp_path.with_name(temp_path.name + ".best")
        best_size: int | None = None
        try:
            source_doc = pymupdf.open(str(source))
            if source_doc.needs_pass and not source_doc.authenticate(password or ""):
                source_doc.close()
                raise PDFPasswordRequiredError("This PDF is password-protected. Enter its password and try again.")
            try:
                for attempt, (dpi, jpeg_quality) in enumerate(attempts, start=1):
                    if cancelled and cancelled():
                        raise InterruptedError("PDF compression was cancelled.")
                    temp_path.unlink(missing_ok=True)
                    raster_doc = pymupdf.open()
                    for page_index in range(source_doc.page_count):
                        page = source_doc.load_page(page_index)
                        pixmap = page.get_pixmap(dpi=dpi, alpha=False, annots=True)
                        image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
                        import io
                        image_data = io.BytesIO()
                        image.save(image_data, format="JPEG", quality=jpeg_quality, optimize=True)
                        new_page = raster_doc.new_page(width=page.rect.width, height=page.rect.height)
                        new_page.insert_image(new_page.rect, stream=image_data.getvalue())
                        if progress:
                            overall = 40 + int(((attempt - 1) * 3 + page_index + 1) * 50 / (len(attempts) * max(source_doc.page_count, 1)))
                            progress(min(overall, 90), f"Compressing page {page_index + 1} at {dpi} DPI")
                    raster_doc.save(str(temp_path), garbage=4, deflate=True)
                    raster_doc.close()
                    current_size = temp_path.stat().st_size
                    if best_size is None or current_size < best_size:
                        shutil.copy2(temp_path, best_path)
                        best_size = current_size
                    if current_size <= target_size:
                        return current_size
            finally:
                source_doc.close()
            if best_size is None:
                raise RuntimeError("Could not produce a compressed PDF.")
            os.replace(best_path, temp_path)
            return best_size
        finally:
            best_path.unlink(missing_ok=True)

    def enlarge(
        self,
        source_path: str | Path,
        output_path: str | Path,
        target_mb: float,
        password: str | None = None,
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
        overwrite: bool = False,
    ) -> PDFOperationResult:
        source = Path(source_path).expanduser().resolve()
        self._reader(source, password)
        target = self._target_size(target_mb)
        source_size = source.stat().st_size
        if target <= source_size:
            raise ValueError(f"Target size must exceed the current PDF size ({self._format_size(source_size)}).")
        output = self._prepare_output(output_path, overwrite)
        temp_path = self._temporary_output(output)
        remaining = target - source_size
        chunk = b" " * min(1024 * 1024, remaining)
        copied = 0
        try:
            with source.open("rb") as source_stream, temp_path.open("xb") as output_stream:
                while block := source_stream.read(1024 * 1024):
                    if cancelled and cancelled():
                        raise InterruptedError("PDF enlargement was cancelled.")
                    output_stream.write(block)
                    copied += len(block)
                    if progress:
                        progress(int(copied * 50 / source_size), "Copying original PDF")
                padding_remaining = remaining
                while padding_remaining > 0:
                    if cancelled and cancelled():
                        raise InterruptedError("PDF enlargement was cancelled.")
                    size = min(len(chunk), padding_remaining)
                    output_stream.write(chunk[:size])
                    padding_remaining -= size
                    if progress:
                        done = remaining - padding_remaining
                        progress(50 + int(done * 50 / remaining), "Adding valid trailing PDF whitespace")
            os.replace(temp_path, output)
        finally:
            temp_path.unlink(missing_ok=True)
        return PDFOperationResult(output, output.stat().st_size, output.stat().st_size >= target, "File size increased by appending trailing whitespace; PDF content and quality are unchanged.")

    def _reader(self, source_path: str | Path, password: str | None = None) -> PdfReader:
        source = Path(source_path).expanduser().resolve()
        if not source.is_file():
            raise FileNotFoundError(f"PDF does not exist: {source}")
        reader = PdfReader(str(source), strict=False)
        if reader.is_encrypted:
            if not password:
                raise PDFPasswordRequiredError("This PDF is password-protected. Enter its password.")
            if not reader.decrypt(password):
                raise PDFPasswordError("The PDF password is incorrect.")
        return reader

    @staticmethod
    def _writer_for_pages(reader: PdfReader, page_indices: Sequence[int]) -> PdfWriter:
        writer = PdfWriter()
        for index in page_indices:
            writer.add_page(reader.pages[index])
        metadata = reader.metadata
        if metadata:
            writer.add_metadata({str(key): str(value) for key, value in metadata.items() if value is not None})
        return writer

    @staticmethod
    def _copy_metadata(writer: PdfWriter, reader: PdfReader) -> None:
        if reader.metadata:
            writer.add_metadata({str(key): str(value) for key, value in reader.metadata.items() if value is not None})

    @staticmethod
    def _encrypt_writer(writer: PdfWriter, password: str | None) -> None:
        if not password:
            raise PDFPasswordRequiredError("A password is required to preserve PDF protection.")
        writer.encrypt(user_password=password, owner_password=password)

    def _write_writer(
        self,
        writer: PdfWriter,
        output_path: str | Path,
        progress: Callable[[int, str], None] | None,
        message: str,
        overwrite: bool = False,
    ) -> PDFOperationResult:
        output = self._prepare_output(output_path, overwrite)
        temp_path = self._temporary_output(output)
        try:
            with temp_path.open("xb") as stream:
                writer.write(stream)
            os.replace(temp_path, output)
        finally:
            temp_path.unlink(missing_ok=True)
        if progress:
            progress(100, message)
        return PDFOperationResult(output, output.stat().st_size, None, message)

    @staticmethod
    def _prepare_output(output_path: str | Path, overwrite: bool = False) -> Path:
        output = Path(output_path).expanduser().resolve()
        if output.suffix.lower() != ".pdf":
            output = output.with_suffix(".pdf")
        if output.exists() and not overwrite:
            raise FileExistsError(f"The output already exists: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)
        return output

    @staticmethod
    def _temporary_output(output: Path) -> Path:
        return output.with_name(f".{output.stem}.{uuid.uuid4().hex}.tmp.pdf")

    @staticmethod
    def _target_size(target_mb: float) -> int:
        if target_mb <= 0 or target_mb > 4096:
            raise ValueError("Target size must be greater than 0 MB and no more than 4096 MB.")
        return int(target_mb * 1024 * 1024)

    @staticmethod
    def _format_size(size: int) -> str:
        return f"{size / (1024 * 1024):.2f} MB"
