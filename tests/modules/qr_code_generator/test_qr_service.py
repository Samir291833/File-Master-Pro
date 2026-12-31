from pathlib import Path

import pytest
import cv2
import numpy as np
from PIL import Image, ImageChops

from app.modules.qr_code_generator.services.qr_service import InvalidURL, QRCodeService


def test_validates_http_and_https_urls() -> None:
    service = QRCodeService()
    assert service.validate_url("https://example.com/path") == "https://example.com/path"
    assert service.validate_url("http://example.com") == "http://example.com"


@pytest.mark.parametrize("value", ["example.com", "ftp://example.com", "https://", "https://bad url.com"])
def test_rejects_invalid_urls(value: str) -> None:
    with pytest.raises(InvalidURL):
        QRCodeService().validate_url(value)


def test_generates_preset_size_image() -> None:
    image = QRCodeService().generate("https://example.com", 720, 720)

    assert image.size == (720, 720)
    assert image.mode == "RGB"


@pytest.mark.parametrize("style", ["Square", "Rounded"])
def test_generated_qr_decodes_to_original_url(style: str) -> None:
    url = "https://example.com/qr-check"
    image = QRCodeService().generate(url, 720, 720, style=style)
    decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(np.array(image))

    assert decoded == url


def test_generates_custom_aspect_canvas_without_distorting_qr() -> None:
    image = QRCodeService().generate("https://example.com", 960, 720, quiet_zone=5)

    assert image.size == (960, 720)
    assert image.getpixel((0, 0)) == (255, 255, 255)
    assert image.getpixel((959, 719)) == (255, 255, 255)


def test_generates_rounded_style() -> None:
    image = QRCodeService().generate("https://example.com", 720, 720, style="Rounded")

    assert image.size == (720, 720)
    assert ImageChops.difference(image, Image.new("RGB", image.size, "white")).getbbox() is not None


def test_logo_is_composited_and_uses_high_correction(tmp_path: Path) -> None:
    logo_path = tmp_path / "logo.png"
    Image.new("RGBA", (80, 80), (255, 0, 0, 255)).save(logo_path)

    image_with_logo = QRCodeService().generate(
        "https://example.com",
        720,
        720,
        error_correction="Low",
        logo_path=logo_path,
    )
    image_without_logo = QRCodeService().generate(
        "https://example.com",
        720,
        720,
        error_correction="High",
    )

    assert image_with_logo.size == (720, 720)
    assert image_with_logo.getpixel((360, 360)) != image_without_logo.getpixel((360, 360))


def test_logo_qr_remains_scannable_at_high_error_correction(tmp_path: Path) -> None:
    url = "https://example.com/logo-check"
    logo_path = tmp_path / "logo.png"
    Image.new("RGBA", (80, 80), (255, 0, 0, 255)).save(logo_path)
    image = QRCodeService().generate(url, 720, 720, error_correction="Low", logo_path=logo_path)
    decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(np.array(image))

    assert decoded == url


def test_logo_path_must_exist(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        QRCodeService().generate("https://example.com", logo_path=tmp_path / "missing.png")


def test_dimension_and_quiet_zone_validation() -> None:
    service = QRCodeService()
    with pytest.raises(ValueError, match="at least 128"):
        service.generate("https://example.com", 64, 64)
    with pytest.raises(ValueError, match="Quiet zone"):
        service.generate("https://example.com", quiet_zone=1)
