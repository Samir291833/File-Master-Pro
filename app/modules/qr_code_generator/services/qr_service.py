from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

import qrcode
from PIL import Image, ImageDraw
from qrcode.constants import (
    ERROR_CORRECT_H,
    ERROR_CORRECT_L,
    ERROR_CORRECT_M,
    ERROR_CORRECT_Q,
)
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers.pil import RoundedModuleDrawer, SquareModuleDrawer


ERROR_CORRECTION = {
    "Low": ERROR_CORRECT_L,
    "Medium": ERROR_CORRECT_M,
    "Quartile": ERROR_CORRECT_Q,
    "High": ERROR_CORRECT_H,
}


class InvalidURL(ValueError):
    pass


class QRCodeService:
    def validate_url(self, url: str) -> str:
        value = url.strip()
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise InvalidURL("Enter a complete web URL beginning with http:// or https://.")
        if any(character.isspace() for character in value):
            raise InvalidURL("URLs cannot contain spaces. Encode spaces as %20.")
        return value

    def generate(
        self,
        url: str,
        width: int = 720,
        height: int = 720,
        style: str = "Square",
        error_correction: str = "Medium",
        quiet_zone: int = 4,
        logo_path: str | Path | None = None,
    ) -> Image.Image:
        content = self.validate_url(url)
        if width < 128 or height < 128:
            raise ValueError("QR image dimensions must be at least 128 pixels.")
        if width > 4096 or height > 4096:
            raise ValueError("QR image dimensions cannot exceed 4096 pixels.")
        if style not in {"Square", "Rounded"}:
            raise ValueError("Choose Square or Rounded module styling.")
        if error_correction not in ERROR_CORRECTION:
            raise ValueError("Choose a supported error-correction level.")
        if not 2 <= quiet_zone <= 16:
            raise ValueError("Quiet zone must be between 2 and 16 modules.")

        has_logo = logo_path is not None
        correction = ERROR_CORRECT_H if has_logo else ERROR_CORRECTION[error_correction]
        qr = qrcode.QRCode(
            version=None,
            error_correction=correction,
            box_size=8,
            border=quiet_zone,
        )
        qr.add_data(content)
        qr.make(fit=True)

        drawer = RoundedModuleDrawer() if style == "Rounded" else SquareModuleDrawer()
        qr_image = qr.make_image(
            image_factory=StyledPilImage,
            module_drawer=drawer,
        ).convert("RGB")

        target_size = min(width, height)
        resample = Image.Resampling.LANCZOS if style == "Rounded" else Image.Resampling.NEAREST
        qr_image = qr_image.resize((target_size, target_size), resample=resample)
        canvas = Image.new("RGB", (width, height), "white")
        canvas.paste(qr_image, ((width - target_size) // 2, (height - target_size) // 2))

        if logo_path is not None:
            self._place_logo(canvas, Path(logo_path))
        return canvas

    @staticmethod
    def _place_logo(canvas: Image.Image, logo_path: Path) -> None:
        if not logo_path.is_file():
            raise FileNotFoundError(f"Logo image does not exist: {logo_path}")

        with Image.open(logo_path) as source:
            logo = source.convert("RGBA")
        max_side = max(1, int(min(canvas.size) * 0.18))
        logo.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        padding = max(5, int(min(canvas.size) * 0.018))
        backing_size = (logo.width + padding * 2, logo.height + padding * 2)
        backing = Image.new("RGB", backing_size, "white")
        mask = Image.new("L", backing_size, 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            (0, 0, backing_size[0] - 1, backing_size[1] - 1),
            radius=max(4, padding),
            fill=255,
        )
        center = ((canvas.width - backing.width) // 2, (canvas.height - backing.height) // 2)
        canvas.paste(backing, center, mask)
        canvas.paste(logo, (center[0] + padding, center[1] + padding), logo)
