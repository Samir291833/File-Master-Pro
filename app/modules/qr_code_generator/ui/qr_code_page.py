from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.modules.qr_code_generator.services.qr_service import InvalidURL, QRCodeService


class QRCodePage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.service = QRCodeService()
        self._generated_image: Image.Image | None = None
        self._preview_pixmap: QPixmap | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(12)

        content = QHBoxLayout()
        content.setSpacing(18)
        outer.addLayout(content, 1)

        controls = QVBoxLayout()
        controls.setSpacing(12)
        content.addLayout(controls, 1)

        url_group = QGroupBox("QR content")
        url_layout = QVBoxLayout(url_group)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://example.com")
        self.url_input.textChanged.connect(self._invalidate_preview)
        url_layout.addWidget(QLabel("Web URL"))
        url_layout.addWidget(self.url_input)
        controls.addWidget(url_group)

        size_group = QGroupBox("Output size")
        size_form = QFormLayout(size_group)
        self.resolution_preset = QComboBox()
        self.resolution_preset.addItems(["720 × 720", "1280 × 1280", "1920 × 1920", "Custom"])
        self.resolution_preset.currentTextChanged.connect(self._on_preset_changed)
        self.width_input = QSpinBox()
        self.width_input.setRange(128, 4096)
        self.width_input.setValue(720)
        self.width_input.valueChanged.connect(self._invalidate_preview)
        self.height_input = QSpinBox()
        self.height_input.setRange(128, 4096)
        self.height_input.setValue(720)
        self.height_input.valueChanged.connect(self._invalidate_preview)
        size_form.addRow("Preset:", self.resolution_preset)
        size_form.addRow("Width (px):", self.width_input)
        size_form.addRow("Height (px):", self.height_input)
        controls.addWidget(size_group)

        style_group = QGroupBox("Module appearance")
        style_row = QHBoxLayout(style_group)
        self.square_style = QRadioButton("Square")
        self.rounded_style = QRadioButton("Rounded")
        self.square_style.setChecked(True)
        self.square_style.toggled.connect(self._invalidate_preview)
        self.rounded_style.toggled.connect(self._invalidate_preview)
        style_row.addWidget(self.square_style)
        style_row.addWidget(self.rounded_style)
        style_row.addStretch()
        controls.addWidget(style_group)

        reliability_group = QGroupBox("Scan reliability")
        reliability_form = QFormLayout(reliability_group)
        self.error_correction = QComboBox()
        self.error_correction.addItems(["Low", "Medium", "Quartile", "High"])
        self.error_correction.setCurrentText("High")
        self.error_correction.currentTextChanged.connect(self._invalidate_preview)
        self.quiet_zone = QSpinBox()
        self.quiet_zone.setRange(2, 16)
        self.quiet_zone.setValue(4)
        self.quiet_zone.valueChanged.connect(self._invalidate_preview)
        reliability_form.addRow("Error correction:", self.error_correction)
        reliability_form.addRow("Quiet zone (modules):", self.quiet_zone)
        controls.addWidget(reliability_group)

        logo_group = QGroupBox("Optional centre logo")
        logo_layout = QHBoxLayout(logo_group)
        self.logo_path = QLineEdit()
        self.logo_path.setReadOnly(True)
        logo_browse = QPushButton("Choose Image")
        logo_browse.clicked.connect(self._browse_logo)
        self.logo_clear = QPushButton("Clear")
        self.logo_clear.clicked.connect(self._clear_logo)
        logo_layout.addWidget(self.logo_path, 1)
        logo_layout.addWidget(logo_browse)
        logo_layout.addWidget(self.logo_clear)
        controls.addWidget(logo_group)

        self.logo_warning = QLabel("A centre logo forces high error correction and is limited in size to protect scannability.")
        self.logo_warning.setWordWrap(True)
        self.logo_warning.setStyleSheet("color: #725b13;")
        self.logo_warning.setVisible(False)
        controls.addWidget(self.logo_warning)
        self.status = QLabel("Enter a URL to generate a QR code.")
        self.status.setWordWrap(True)
        controls.addWidget(self.status)

        action_row = QHBoxLayout()
        self.generate_button = QPushButton("Generate Preview")
        self.generate_button.clicked.connect(self._generate_preview)
        self.save_button = QPushButton("Save PNG")
        self.save_button.setEnabled(False)
        self.save_button.clicked.connect(self._save_image)
        action_row.addWidget(self.generate_button)
        action_row.addWidget(self.save_button)
        controls.addLayout(action_row)
        controls.addStretch()

        preview_group = QGroupBox("Preview")
        preview_layout = QVBoxLayout(preview_group)
        self.preview = QLabel("Preview will appear here")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(360, 360)
        self.preview.setStyleSheet("QLabel { background: white; border: 1px solid #d5d9de; color: #64707a; }")
        preview_layout.addWidget(self.preview, 1)
        content.addWidget(preview_group, 1)

        self._on_preset_changed(self.resolution_preset.currentText())

    def _on_preset_changed(self, value: str) -> None:
        dimensions = {
            "720 × 720": 720,
            "1280 × 1280": 1280,
            "1920 × 1920": 1920,
        }
        if value in dimensions:
            self.width_input.blockSignals(True)
            self.height_input.blockSignals(True)
            self.width_input.setValue(dimensions[value])
            self.height_input.setValue(dimensions[value])
            self.width_input.blockSignals(False)
            self.height_input.blockSignals(False)
            self.width_input.setEnabled(False)
            self.height_input.setEnabled(False)
        else:
            self.width_input.setEnabled(True)
            self.height_input.setEnabled(True)
        self._invalidate_preview()

    def _browse_logo(self) -> None:
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            "Choose Centre Logo",
            "",
            "Image files (*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff)",
        )
        if file_name:
            self.logo_path.setText(file_name)
            self.logo_warning.setVisible(True)
            self._invalidate_preview()

    def _clear_logo(self) -> None:
        self.logo_path.clear()
        self.logo_warning.setVisible(False)
        self._invalidate_preview()

    def _invalidate_preview(self, *_args) -> None:
        if self._generated_image is not None:
            self._generated_image = None
            self._preview_pixmap = None
            self.preview.setPixmap(QPixmap())
            self.preview.setText("Settings changed. Generate a new preview.")
            self.save_button.setEnabled(False)

    def _generate_preview(self) -> None:
        try:
            url = self.service.validate_url(self.url_input.text())
            image = self.service.generate(
                url,
                self.width_input.value(),
                self.height_input.value(),
                "Rounded" if self.rounded_style.isChecked() else "Square",
                self.error_correction.currentText(),
                self.quiet_zone.value(),
                self.logo_path.text().strip() or None,
            )
            stream = BytesIO()
            image.save(stream, format="PNG")
            pixmap = QPixmap()
            if not pixmap.loadFromData(stream.getvalue(), "PNG"):
                raise RuntimeError("The QR preview could not be rendered.")
            self._generated_image = image
            self._preview_pixmap = pixmap
            self._show_preview()
            if self.logo_path.text().strip():
                self.status.setText("Preview ready. High error correction is enabled for the centre logo.")
            else:
                self.status.setText(f"Preview ready at {image.width} × {image.height} pixels.")
            self.save_button.setEnabled(True)
        except (InvalidURL, OSError, ValueError, RuntimeError) as exc:
            self._generated_image = None
            self._preview_pixmap = None
            self.save_button.setEnabled(False)
            self.preview.setPixmap(QPixmap())
            self.preview.setText("Preview will appear here")
            self.status.setText(str(exc))
            QMessageBox.warning(self, "QR Code Not Generated", str(exc))

    def _show_preview(self) -> None:
        if self._preview_pixmap is None:
            return
        available = self.preview.contentsRect().size()
        self.preview.setText("")
        self.preview.setPixmap(
            self._preview_pixmap.scaled(
                available,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._preview_pixmap is not None:
            self._show_preview()

    def _save_image(self) -> None:
        if self._generated_image is None:
            return
        default_name = "qr-code.png"
        parsed = self.url_input.text().strip()
        if parsed:
            host = parsed.removeprefix("https://").removeprefix("http://").split("/", 1)[0]
            if host:
                default_name = f"qr-{host.replace(':', '-')}.png"
        file_name, _ = QFileDialog.getSaveFileName(
            self,
            "Save QR Code",
            default_name,
            "PNG image (*.png)",
        )
        if not file_name:
            return
        output = Path(file_name)
        if output.suffix.lower() != ".png":
            output = output.with_suffix(".png")
        if output.exists():
            answer = QMessageBox.question(
                self,
                "Overwrite QR Image",
                f"The file already exists:\n{output}\n\nOverwrite it?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        try:
            self._generated_image.save(output, format="PNG")
            self.status.setText(f"QR code saved: {output}")
            QMessageBox.information(self, "QR Code Saved", f"QR code saved successfully:\n{output}")
        except OSError as exc:
            self.status.setText(f"Save failed: {exc}")
            QMessageBox.critical(self, "Save Failed", str(exc))
