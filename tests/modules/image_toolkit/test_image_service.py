from pathlib import Path

from PIL import Image

from app.modules.image_toolkit.services.image_service import ImageSettings, ImageToolkitService


def make_image(path: Path, size: tuple[int, int] = (120, 80), mode: str = "RGB") -> Path:
    image = Image.new(mode, size, (220, 40, 30) if mode != "RGBA" else (220, 40, 30, 120))
    image.save(path)
    return path


def run_one(source: Path, output_dir: Path, settings: ImageSettings):
    return ImageToolkitService().process_batch([source], output_dir, settings).results[0]


def test_resize_batch_preserves_aspect_ratio_and_originals(tmp_path: Path) -> None:
    source_dir = tmp_path / "source"
    output_dir = tmp_path / "output"
    source_dir.mkdir()
    first = make_image(source_dir / "first.png", (120, 80))
    second = make_image(source_dir / "second.png", (60, 120))

    report = ImageToolkitService().process_batch(
        [first, second], output_dir, ImageSettings("Resize", width=100, height=100, lock_aspect=True)
    )

    assert report.succeeded == 2
    assert Image.open(output_dir / "first.png").size == (100, 67)
    assert Image.open(output_dir / "second.png").size == (50, 100)
    assert first.exists() and second.exists()


def test_resize_unlocked_uses_exact_dimensions(tmp_path: Path) -> None:
    source = make_image(tmp_path / "source.png")
    result = run_one(source, tmp_path / "out", ImageSettings("Resize", width=90, height=90, lock_aspect=False))

    assert result.success
    assert Image.open(result.output).size == (90, 90)


def test_crop_uses_normalized_selection(tmp_path: Path) -> None:
    source = make_image(tmp_path / "source.png", (200, 100))
    result = run_one(source, tmp_path / "out", ImageSettings("Crop", crop_box=(0.25, 0.2, 0.75, 0.8)))

    assert result.success
    assert Image.open(result.output).size == (100, 60)


def test_format_conversion_flattens_alpha_for_jpeg(tmp_path: Path) -> None:
    source = make_image(tmp_path / "transparent.png", (80, 60), "RGBA")
    result = run_one(source, tmp_path / "out", ImageSettings("Convert", output_format="JPEG"))

    assert result.success
    with Image.open(result.output) as output:
        assert output.format == "JPEG"
        assert output.mode == "RGB"
    assert source.exists()


def test_rotate_and_flip_batch_operations(tmp_path: Path) -> None:
    source = make_image(tmp_path / "source.png", (80, 40))
    result = run_one(source, tmp_path / "out", ImageSettings("Rotate / Flip", rotation="90° clockwise", horizontal_flip=True))

    assert result.success
    assert Image.open(result.output).size == (40, 80)


def test_compress_targets_jpeg_size_and_reports_actual(tmp_path: Path) -> None:
    source = make_image(tmp_path / "source.png", (512, 512))
    result = run_one(
        source,
        tmp_path / "out",
        ImageSettings("Compress", output_format="JPEG", target_mb=0.1),
    )

    assert result.success
    assert result.output_size == result.output.stat().st_size
    assert result.target_met is not None


def test_enlarge_png_uses_valid_metadata_without_changing_pixels(tmp_path: Path) -> None:
    source = make_image(tmp_path / "source.png", (64, 64))
    original_pixels = Image.open(source).convert("RGB").tobytes()
    result = run_one(source, tmp_path / "out", ImageSettings("Enlarge", target_mb=0.1))

    assert result.success
    assert result.output_size >= int(0.1 * 1024 * 1024)
    with Image.open(result.output) as enlarged:
        assert enlarged.convert("RGB").tobytes() == original_pixels


def test_enlarge_jpeg_uses_valid_comment_without_changing_pixels(tmp_path: Path) -> None:
    source = make_image(tmp_path / "source.jpg", (64, 64))
    original_pixels = Image.open(source).convert("RGB").tobytes()
    result = run_one(source, tmp_path / "out", ImageSettings("Enlarge", target_mb=0.1))

    assert result.success
    assert result.output_size >= int(0.1 * 1024 * 1024)
    with Image.open(result.output) as enlarged:
        assert enlarged.convert("RGB").tobytes() == original_pixels


def test_existing_outputs_get_unique_names_without_overwrite(tmp_path: Path) -> None:
    source = make_image(tmp_path / "source.png")
    output = tmp_path / "out"
    output.mkdir()
    (output / "source.png").write_text("keep", encoding="utf-8")

    result = run_one(source, output, ImageSettings("Convert", output_format="PNG"))

    assert result.success
    assert result.output.name == "source_1.png"
    assert (output / "source.png").read_text(encoding="utf-8") == "keep"


def test_batch_reports_per_image_failure_and_success(tmp_path: Path) -> None:
    valid = make_image(tmp_path / "valid.png")
    unsupported = tmp_path / "unsupported.gif"
    unsupported.write_bytes(b"not supported")

    report = ImageToolkitService().process_batch(
        [valid, unsupported], tmp_path / "out", ImageSettings("Convert", output_format="PNG")
    )

    assert report.succeeded == 1
    assert report.failed == 1
    assert report.results[1].message


def test_rejects_missing_crop_rectangle(tmp_path: Path) -> None:
    source = make_image(tmp_path / "source.png")
    result = run_one(source, tmp_path / "out", ImageSettings("Crop"))

    assert not result.success
    assert "crop area" in result.message.lower()
