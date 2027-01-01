from __future__ import annotations

import hashlib
import os
import struct
import uuid
import zlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageOps


SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
FORMAT_EXTENSIONS = {"PNG": ".png", "JPG": ".jpg", "JPEG": ".jpg", "WEBP": ".webp"}


@dataclass
class ImageSettings:
    operation: str
    width: int | None = None
    height: int | None = None
    lock_aspect: bool = True
    crop_box: tuple[float, float, float, float] | None = None
    output_format: str | None = None
    target_mb: float | None = None
    quality: int = 88
    rotation: str | None = None
    horizontal_flip: bool = False
    vertical_flip: bool = False
    preserve_metadata: bool = True
    jpeg_background: tuple[int, int, int] = (255, 255, 255)


@dataclass
class ImageItemResult:
    source: Path
    output: Path | None
    success: bool
    original_size: int
    output_size: int = 0
    message: str = ""
    target_met: bool | None = None


@dataclass
class ImageBatchReport:
    results: list[ImageItemResult] = field(default_factory=list)

    @property
    def succeeded(self) -> int:
        return sum(result.success for result in self.results)

    @property
    def failed(self) -> int:
        return len(self.results) - self.succeeded


class ImageToolkitService:
    def process_batch(
        self,
        input_paths: Sequence[str | Path],
        output_directory: str | Path,
        settings: ImageSettings,
        progress: Callable[[int, str], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> ImageBatchReport:
        if not input_paths:
            raise ValueError("Select one or more images first.")
        destination = Path(output_directory).expanduser().resolve()
        destination.mkdir(parents=True, exist_ok=True)
        report = ImageBatchReport()

        for index, raw_path in enumerate(input_paths, start=1):
            if cancelled and cancelled():
                raise InterruptedError("Image processing was cancelled.")
            source = Path(raw_path).expanduser().resolve()
            try:
                output, target_met, message = self._process_one(source, destination, settings, cancelled)
                report.results.append(
                    ImageItemResult(source, output, True, source.stat().st_size, output.stat().st_size, message, target_met)
                )
            except Exception as exc:
                report.results.append(
                    ImageItemResult(source, None, False, source.stat().st_size if source.exists() else 0, message=str(exc))
                )
            if progress:
                progress(int(index * 100 / len(input_paths)), f"Processed {source.name}")
        return report

    def _process_one(
        self,
        source: Path,
        output_directory: Path,
        settings: ImageSettings,
        cancelled: Callable[[], bool] | None,
    ) -> tuple[Path, bool | None, str]:
        if not source.is_file():
            raise FileNotFoundError(f"Image does not exist: {source}")
        if source.suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise ValueError(f"Unsupported image type: {source.suffix or 'unknown'}")
        output_format = (settings.output_format or source.suffix.lstrip(".")).upper()
        if output_format == "JPG":
            output_format = "JPEG"
        if output_format not in {"PNG", "JPEG", "WEBP"}:
            raise ValueError(f"Unsupported output format: {output_format}")
        if settings.operation not in {"Resize", "Crop", "Compress", "Enlarge", "Convert", "Rotate / Flip"}:
            raise ValueError(f"Unsupported image operation: {settings.operation}")

        with Image.open(source) as opened:
            image = ImageOps.exif_transpose(opened).copy()
            metadata = self._metadata(opened, settings.preserve_metadata)

        target_name = source.stem + FORMAT_EXTENSIONS[output_format]
        output = self._unique_path(output_directory / target_name)
        temp_path = output.with_name(f".{output.stem}.{uuid.uuid4().hex}.tmp{output.suffix}")
        target_met: bool | None = None
        message = "Processed successfully"

        try:
            if settings.operation == "Resize":
                image = self._resize(image, settings)
                self._save_image(image, temp_path, output_format, settings, metadata)
            elif settings.operation == "Crop":
                image = self._crop(image, settings.crop_box)
                self._save_image(image, temp_path, output_format, settings, metadata)
            elif settings.operation == "Convert":
                self._save_image(image, temp_path, output_format, settings, metadata)
            elif settings.operation == "Rotate / Flip":
                image = self._rotate_flip(image, settings)
                self._save_image(image, temp_path, output_format, settings, metadata)
            elif settings.operation == "Compress":
                if settings.target_mb is None or settings.target_mb <= 0:
                    raise ValueError("Enter a target file size greater than zero MB.")
                target_bytes = int(settings.target_mb * 1024 * 1024)
                target_met = self._compress_to_target(image, temp_path, output_format, target_bytes, settings, metadata, cancelled)
                message = "Target size reached" if target_met else "Target size could not be reached; best valid output saved"
            elif settings.operation == "Enlarge":
                if settings.target_mb is None or settings.target_mb <= 0:
                    raise ValueError("Enter a target file size greater than zero MB.")
                target_bytes = int(settings.target_mb * 1024 * 1024)
                target_met = self._enlarge_to_target(image, temp_path, output_format, target_bytes, settings, metadata)
                message = "Target size reached without improving image quality" if target_met else "Target size could not be reached"

            if cancelled and cancelled():
                raise InterruptedError("Image processing was cancelled.")
            os.replace(temp_path, output)
            return output, target_met, message
        finally:
            temp_path.unlink(missing_ok=True)

    @staticmethod
    def _metadata(source: Image.Image, preserve: bool) -> dict:
        if not preserve:
            return {}
        metadata = {}
        exif = source.getexif()
        if exif:
            exif.pop(274, None)
            metadata["exif"] = exif.tobytes()
        icc_profile = source.info.get("icc_profile")
        if icc_profile:
            metadata["icc_profile"] = icc_profile
        return metadata

    @staticmethod
    def _resize(image: Image.Image, settings: ImageSettings) -> Image.Image:
        if not settings.width or not settings.height:
            raise ValueError("Enter both target width and height.")
        if settings.width < 1 or settings.height < 1:
            raise ValueError("Image dimensions must be positive.")
        if settings.lock_aspect:
            return ImageOps.contain(image, (settings.width, settings.height), method=Image.Resampling.LANCZOS)
        return image.resize((settings.width, settings.height), Image.Resampling.LANCZOS)

    @staticmethod
    def _crop(image: Image.Image, crop_box: tuple[float, float, float, float] | None) -> Image.Image:
        if crop_box is None:
            raise ValueError("Select a crop area in the preview first.")
        left, top, right, bottom = crop_box
        if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
            raise ValueError("Crop area is invalid or empty.")
        box = (
            round(left * image.width),
            round(top * image.height),
            round(right * image.width),
            round(bottom * image.height),
        )
        return image.crop(box)

    @staticmethod
    def _rotate_flip(image: Image.Image, settings: ImageSettings) -> Image.Image:
        if settings.rotation == "90° clockwise":
            image = image.rotate(-90, expand=True)
        elif settings.rotation == "90° counterclockwise":
            image = image.rotate(90, expand=True)
        elif settings.rotation == "180°":
            image = image.rotate(180, expand=True)
        if settings.horizontal_flip:
            image = ImageOps.mirror(image)
        if settings.vertical_flip:
            image = ImageOps.flip(image)
        return image

    def _compress_to_target(
        self,
        image: Image.Image,
        temp_path: Path,
        output_format: str,
        target_bytes: int,
        settings: ImageSettings,
        metadata: dict,
        cancelled: Callable[[], bool] | None,
    ) -> bool:
        attempts = [95, 88, 80, 72, 64, 56, 48, 40, 32, 24]
        if output_format == "PNG":
            attempts = [1]
        smallest_size: int | None = None
        best_path = temp_path.with_name(temp_path.name + ".best")
        try:
            for quality in attempts:
                if cancelled and cancelled():
                    raise InterruptedError("Image compression was cancelled.")
                temp_path.unlink(missing_ok=True)
                self._save_image(image, temp_path, output_format, settings, metadata, quality)
                size = temp_path.stat().st_size
                if smallest_size is None or size < smallest_size:
                    shutil_copy(temp_path, best_path)
                    smallest_size = size
                if size <= target_bytes:
                    return True
            if best_path.exists():
                os.replace(best_path, temp_path)
            return smallest_size is not None and smallest_size <= target_bytes
        finally:
            best_path.unlink(missing_ok=True)

    def _enlarge_to_target(
        self,
        image: Image.Image,
        temp_path: Path,
        output_format: str,
        target_bytes: int,
        settings: ImageSettings,
        metadata: dict,
    ) -> bool:
        if target_bytes > 32 * 1024 * 1024:
            raise ValueError("Image enlargement is limited to 32 MB to avoid excessive memory use.")
        self._save_image(image, temp_path, output_format, settings, metadata, quality=100)
        current_size = temp_path.stat().st_size
        if current_size >= target_bytes:
            return True

        padding_size = target_bytes - current_size
        seed = temp_path.read_bytes()[:4096]
        padding = hashlib.shake_256(seed).hexdigest(padding_size // 2 + padding_size % 2).encode("ascii")[:padding_size]
        if output_format == "PNG":
            self._append_png_text_chunk(temp_path, padding)
        elif output_format == "JPEG":
            self._append_jpeg_comment(temp_path, padding)
        else:
            return False
        return temp_path.stat().st_size >= target_bytes

    @staticmethod
    def _append_png_text_chunk(path: Path, payload: bytes) -> None:
        key = b"MUFIMPadding"
        data = key + b"\x00" + payload
        chunk_type = b"tEXt"
        chunk = struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", zlib.crc32(chunk_type + data) & 0xFFFFFFFF)
        content = path.read_bytes()
        iend = content.rfind(b"IEND")
        if iend < 4:
            raise ValueError("PNG end marker was not found.")
        path.write_bytes(content[:iend - 4] + chunk + content[iend - 4:])

    @staticmethod
    def _append_jpeg_comment(path: Path, payload: bytes) -> None:
        content = path.read_bytes()
        eoi = content.rfind(b"\xff\xd9")
        if eoi < 0:
            raise ValueError("JPEG end marker was not found.")
        segments = bytearray()
        for start in range(0, len(payload), 65533):
            part = payload[start:start + 65533]
            segments.extend(b"\xff\xfe")
            segments.extend(struct.pack(">H", len(part) + 2))
            segments.extend(part)
        path.write_bytes(content[:eoi] + segments + content[eoi:])

    @staticmethod
    def _save_image(
        image: Image.Image,
        path: Path,
        output_format: str,
        settings: ImageSettings,
        metadata: dict,
        quality: int | None = None,
    ) -> None:
        options = dict(metadata)
        if output_format == "JPEG":
            if image.mode in {"RGBA", "LA", "P"}:
                foreground = image.convert("RGBA")
                background = Image.new("RGB", foreground.size, settings.jpeg_background)
                background.paste(foreground, mask=foreground.getchannel("A"))
                image = background
            else:
                image = image.convert("RGB")
            options.update({"quality": quality or settings.quality, "optimize": True, "progressive": True})
        elif output_format == "WEBP":
            options.update({"quality": quality or settings.quality, "method": 6})
        elif output_format == "PNG":
            options.update({"optimize": True})
        image.save(path, format=output_format, **options)

    @staticmethod
    def _unique_path(path: Path) -> Path:
        candidate = path
        counter = 1
        while candidate.exists():
            candidate = path.with_name(f"{path.stem}_{counter}{path.suffix}")
            counter += 1
        return candidate


def shutil_copy(source: Path, destination: Path) -> None:
    import shutil
    shutil.copy2(source, destination)
