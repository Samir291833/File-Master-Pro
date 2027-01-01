from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageOps, ImageQt
from PySide6.QtCore import QObject, QPointF, QRectF, QThread, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QDoubleSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.modules.image_toolkit.services.image_service import ImageSettings, ImageToolkitService


SUPPORTED_IMAGE_FILTER = "Images (*.png *.jpg *.jpeg *.webp)"


class CropPreview(QWidget):
    crop_changed = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(320, 280)
        self.setMouseTracking(True)
        self._pixmap: QPixmap | None = None
        self._crop: tuple[float, float, float, float] | None = None
        self._drag_start: QPointF | None = None
        self._drag_current: QPointF | None = None
        self._display_rect = QRectF()
        self._aspect: float | None = None

    @property
    def crop_box(self) -> tuple[float, float, float, float] | None:
        return self._crop

    def set_image(self, image: Image.Image | None) -> None:
        if image is None:
            self._pixmap = None
            self._crop = None
        else:
            preview = image.copy()
            preview.thumbnail((1600, 1200), Image.Resampling.LANCZOS)
            self._pixmap = QPixmap.fromImage(ImageQt.toqimage(preview))
            self._crop = None
        self.update()

    def set_aspect_ratio(self, ratio: float | None) -> None:
        self._aspect = ratio
        self._crop = None
        self.update()

    def _constrain_drag_point(self, point: QPointF) -> QPointF:
        point = self._clamp_point(point)
        if self._aspect is None or self._drag_start is None:
            return point
        start = self._clamp_point(self._drag_start)
        dx = point.x() - start.x()
        dy = point.y() - start.y()
        display_ratio = self._aspect * self._display_rect.width() / self._display_rect.height()
        if abs(dx) >= abs(dy) * display_ratio:
            dy = (1 if dy >= 0 else -1) * abs(dx) / display_ratio
        else:
            dx = (1 if dx >= 0 else -1) * abs(dy) * display_ratio
        max_dx = self._display_rect.right() - start.x() if dx >= 0 else start.x() - self._display_rect.left()
        max_dy = self._display_rect.bottom() - start.y() if dy >= 0 else start.y() - self._display_rect.top()
        scale = min(
            1.0,
            max_dx / abs(dx) if dx else 1.0,
            max_dy / abs(dy) if dy else 1.0,
        )
        return QPointF(start.x() + dx * scale, start.y() + dy * scale)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#edf0f2"))
        if self._pixmap is None:
            painter.setPen(QColor("#64707a"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Select an image to preview and crop")
            return

        pixmap_size = self._pixmap.size()
        scale = min(self.width() / pixmap_size.width(), self.height() / pixmap_size.height())
        display_width = pixmap_size.width() * scale
        display_height = pixmap_size.height() * scale
        left = (self.width() - display_width) / 2
        top = (self.height() - display_height) / 2
        self._display_rect = QRectF(left, top, display_width, display_height)
        painter.drawPixmap(self._display_rect, self._pixmap, QRectF(self._pixmap.rect()))

        box = self._current_crop_rect()
        if box is None:
            return
        painter.fillRect(self._display_rect, QColor(0, 0, 0, 105))
        painter.drawPixmap(box, self._pixmap, QRectF(
            (box.left() - self._display_rect.left()) * self._pixmap.width() / self._display_rect.width(),
            (box.top() - self._display_rect.top()) * self._pixmap.height() / self._display_rect.height(),
            box.width() * self._pixmap.width() / self._display_rect.width(),
            box.height() * self._pixmap.height() / self._display_rect.height(),
        ))
        painter.setPen(QPen(QColor("#ffffff"), 2))
        painter.drawRect(box)

    def _current_crop_rect(self) -> QRectF | None:
        if self._drag_start is not None and self._drag_current is not None:
            start = self._clamp_point(self._drag_start)
            current = self._constrain_drag_point(self._drag_current)
            return QRectF(start, current).normalized()
        if self._crop is None:
            return None
        left, top, right, bottom = self._crop
        return QRectF(
            self._display_rect.left() + left * self._display_rect.width(),
            self._display_rect.top() + top * self._display_rect.height(),
            (right - left) * self._display_rect.width(),
            (bottom - top) * self._display_rect.height(),
        )

    def _clamp_point(self, point: QPointF) -> QPointF:
        return QPointF(
            min(max(point.x(), self._display_rect.left()), self._display_rect.right()),
            min(max(point.y(), self._display_rect.top()), self._display_rect.bottom()),
        )

    def mousePressEvent(self, event) -> None:
        if self._pixmap is None or not self._display_rect.contains(event.position()):
            return
        self._drag_start = event.position()
        self._drag_current = event.position()
        self.update()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_start is not None:
            self._drag_current = self._constrain_drag_point(event.position())
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if self._pixmap is None or self._drag_start is None:
            return
        self._drag_current = self._constrain_drag_point(event.position())
        rectangle = self._current_crop_rect()
        self._drag_start = None
        self._drag_current = None
        if rectangle is None or rectangle.width() < 3 or rectangle.height() < 3:
            self.update()
            return
        left = (rectangle.left() - self._display_rect.left()) / self._display_rect.width()
        top = (rectangle.top() - self._display_rect.top()) / self._display_rect.height()
        right = (rectangle.right() - self._display_rect.left()) / self._display_rect.width()
        bottom = (rectangle.bottom() - self._display_rect.top()) / self._display_rect.height()
        self._crop = (left, top, right, bottom)
        self.crop_changed.emit(self._crop)
        self.update()


class ImageWorker(QObject):
    progress = Signal(int, str)
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.operation = None
        self._cancelled = False

    def set_operation(self, operation) -> None:
        self.operation = operation
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        if self.operation is None:
            return
        try:
            self.finished.emit(self.operation(progress=self.progress.emit, cancelled=lambda: self._cancelled))
        except Exception as exc:
            self.failed.emit(str(exc))


class ImageToolkitPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.service = ImageToolkitService()
        self._thread: QThread | None = None
        self._worker: ImageWorker | None = None
        self._busy = False
        self._preview_image: Image.Image | None = None
        self._batch_report = None

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        top_row = QHBoxLayout()
        self.add_images = QPushButton("Add Images")
        self.add_images.clicked.connect(self._add_images)
        self.remove_images = QPushButton("Remove Selected")
        self.remove_images.clicked.connect(self._remove_selected)
        self.clear_images = QPushButton("Clear All")
        self.clear_images.clicked.connect(self._clear_all)
        for button in (self.add_images, self.remove_images, self.clear_images):
            top_row.addWidget(button)
        top_row.addStretch()
        top_row.addWidget(QLabel("Operation:"))
        self.operation = QComboBox()
        self.operation.addItems(["Resize", "Crop", "Compress", "Enlarge", "Convert", "Rotate / Flip"])
        self.operation.currentTextChanged.connect(self._update_operation_controls)
        top_row.addWidget(self.operation)
        root.addLayout(top_row)

        body = QHBoxLayout()
        self.image_list = QListWidget()
        self.image_list.setMinimumWidth(210)
        self.image_list.currentItemChanged.connect(self._show_selected_preview)
        body.addWidget(self.image_list, 1)

        preview_column = QVBoxLayout()
        self.preview = CropPreview()
        preview_column.addWidget(self.preview, 1)
        self.crop_aspect = QComboBox()
        self.crop_aspect.addItems(["Freeform", "1:1", "4:3", "3:2", "16:9"])
        self.crop_aspect.currentTextChanged.connect(self._set_crop_aspect)
        self.crop_aspect_label = QLabel("Crop aspect:")
        crop_row = QHBoxLayout()
        crop_row.addWidget(self.crop_aspect_label)
        crop_row.addWidget(self.crop_aspect)
        crop_row.addStretch()
        preview_column.addLayout(crop_row)
        body.addLayout(preview_column, 3)
        root.addLayout(body, 1)

        self.options = QWidget()
        self.options_layout = QHBoxLayout(self.options)
        self.options_layout.setContentsMargins(0, 0, 0, 0)
        self._build_option_controls()
        root.addWidget(self.options)

        output_row = QHBoxLayout()
        output_row.addWidget(QLabel("Output folder:"))
        self.output_directory = QLineEdit()
        self.output_directory.setReadOnly(True)
        browse_output = QPushButton("Choose Folder")
        browse_output.clicked.connect(self._browse_output)
        output_row.addWidget(self.output_directory, 1)
        output_row.addWidget(browse_output)
        root.addLayout(output_row)

        actions = QHBoxLayout()
        self.run_button = QPushButton("Process Batch")
        self.run_button.clicked.connect(self._start_processing)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._cancel_processing)
        actions.addWidget(self.run_button)
        actions.addWidget(self.cancel_button)
        actions.addStretch()
        root.addLayout(actions)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        root.addWidget(self.progress)
        self.status = QLabel("Add one or more images to begin.")
        root.addWidget(self.status)
        self.results = QListWidget()
        self.results.setMaximumHeight(110)
        root.addWidget(self.results)

        self._update_operation_controls()
        self._ensure_worker()

    def _build_option_controls(self) -> None:
        self.resize_options = QWidget()
        resize_form = QFormLayout(self.resize_options)
        self.resize_preset = QComboBox()
        self.resize_preset.addItems(["Custom", "320 × 240", "640 × 480", "1280 × 720", "1920 × 1080"])
        self.resize_preset.currentTextChanged.connect(self._resize_preset_changed)
        self.resize_width = QSpinBox()
        self.resize_width.setRange(1, 20000)
        self.resize_width.setValue(1280)
        self.resize_height = QSpinBox()
        self.resize_height.setRange(1, 20000)
        self.resize_height.setValue(720)
        self.aspect_lock = QCheckBox("Lock aspect ratio")
        self.aspect_lock.setChecked(True)
        resize_form.addRow("Preset:", self.resize_preset)
        resize_form.addRow("Width:", self.resize_width)
        resize_form.addRow("Height:", self.resize_height)
        resize_form.addRow("", self.aspect_lock)

        self.size_options = QWidget()
        size_form = QFormLayout(self.size_options)
        self.target_mb = QDoubleSpinBox()
        self.target_mb.setRange(0.01, 32)
        self.target_mb.setDecimals(2)
        self.target_mb.setValue(1.0)
        self.quality = QSpinBox()
        self.quality.setRange(1, 100)
        self.quality.setValue(88)
        size_form.addRow("Target size:", self.target_mb)
        size_form.addRow("Quality:", self.quality)
        self.size_note = QLabel("Size targets are best-effort. The actual result will be reported.")
        self.size_note.setWordWrap(True)
        size_form.addRow("", self.size_note)

        self.convert_options = QWidget()
        convert_form = QFormLayout(self.convert_options)
        self.output_format = QComboBox()
        self.output_format.addItems(["Keep original", "PNG", "JPG", "WEBP"])
        convert_form.addRow("Output format:", self.output_format)
        self.metadata_preserve = QCheckBox("Preserve metadata and color profile where supported")
        self.metadata_preserve.setChecked(True)
        convert_form.addRow("", self.metadata_preserve)
        self.jpeg_background = QComboBox()
        self.jpeg_background.addItem("White background", (255, 255, 255))
        self.jpeg_background.addItem("Black background", (0, 0, 0))
        self.jpeg_background.addItem("Gray background", (128, 128, 128))
        convert_form.addRow("Transparency to JPG:", self.jpeg_background)

        self.transform_options = QWidget()
        transform_form = QFormLayout(self.transform_options)
        self.rotation = QComboBox()
        self.rotation.addItems(["None", "90° clockwise", "90° counterclockwise", "180°"])
        self.flip_horizontal = QCheckBox("Flip horizontally")
        self.flip_vertical = QCheckBox("Flip vertically")
        transform_form.addRow("Rotation:", self.rotation)
        transform_form.addRow("", self.flip_horizontal)
        transform_form.addRow("", self.flip_vertical)

        self.options_layout.addWidget(self.resize_options)
        self.options_layout.addWidget(self.size_options)
        self.options_layout.addWidget(self.convert_options)
        self.options_layout.addWidget(self.transform_options)
        self.options_layout.addStretch()

    def _update_operation_controls(self, *_args) -> None:
        operation = self.operation.currentText()
        self.resize_options.setVisible(operation == "Resize")
        self.size_options.setVisible(operation in {"Compress", "Enlarge"})
        self.convert_options.setVisible(operation == "Convert")
        self.transform_options.setVisible(operation == "Rotate / Flip")
        self.crop_aspect_label.setVisible(operation == "Crop")
        self.crop_aspect.setVisible(operation == "Crop")
        if operation != "Crop":
            self.preview.set_aspect_ratio(None)

    def _resize_preset_changed(self, value: str) -> None:
        dimensions = {
            "320 × 240": (320, 240),
            "640 × 480": (640, 480),
            "1280 × 720": (1280, 720),
            "1920 × 1080": (1920, 1080),
        }
        if value in dimensions:
            width, height = dimensions[value]
            self.resize_width.setValue(width)
            self.resize_height.setValue(height)

    def _set_crop_aspect(self, value: str) -> None:
        ratios = {"Freeform": None, "1:1": 1, "4:3": 4 / 3, "3:2": 3 / 2, "16:9": 16 / 9}
        self.preview.set_aspect_ratio(ratios[value])

    def _add_images(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Select Images", "", SUPPORTED_IMAGE_FILTER)
        existing = {self.image_list.item(index).data(Qt.ItemDataRole.UserRole) for index in range(self.image_list.count())}
        for raw_path in paths:
            path = str(Path(raw_path).expanduser().resolve())
            if path not in existing:
                item = QListWidgetItem(Path(path).name)
                item.setToolTip(path)
                item.setData(Qt.ItemDataRole.UserRole, path)
                self.image_list.addItem(item)
                existing.add(path)
        if self.image_list.count() and self.image_list.currentRow() < 0:
            self.image_list.setCurrentRow(0)
        self.status.setText(f"{self.image_list.count()} image(s) selected")

    def _remove_selected(self) -> None:
        for item in self.image_list.selectedItems():
            self.image_list.takeItem(self.image_list.row(item))
        self._show_selected_preview()

    def _clear_all(self) -> None:
        self.image_list.clear()
        self.preview.set_image(None)
        self._preview_image = None
        self.status.setText("Add one or more images to begin.")

    def _show_selected_preview(self, *_args) -> None:
        item = self.image_list.currentItem()
        if item is None:
            self._preview_image = None
            self.preview.set_image(None)
            return
        try:
            with Image.open(item.data(Qt.ItemDataRole.UserRole)) as source:
                self._preview_image = ImageOps.exif_transpose(source).copy()
            self.preview.set_image(self._preview_image)
        except Exception as exc:
            self._preview_image = None
            self.preview.set_image(None)
            self.status.setText(f"Preview unavailable: {exc}")

    def _browse_output(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose Output Folder")
        if folder:
            self.output_directory.setText(folder)

    def _settings_for_batch(self) -> ImageSettings:
        operation = self.operation.currentText()
        output_format = self.output_format.currentText()
        if output_format == "Keep original":
            output_format = None
        return ImageSettings(
            operation=operation,
            width=self.resize_width.value(),
            height=self.resize_height.value(),
            lock_aspect=self.aspect_lock.isChecked(),
            crop_box=self.preview.crop_box,
            output_format=output_format,
            target_mb=self.target_mb.value() if operation in {"Compress", "Enlarge"} else None,
            quality=self.quality.value(),
            rotation=None if self.rotation.currentText() == "None" else self.rotation.currentText(),
            horizontal_flip=self.flip_horizontal.isChecked(),
            vertical_flip=self.flip_vertical.isChecked(),
            preserve_metadata=self.metadata_preserve.isChecked(),
            jpeg_background=self.jpeg_background.currentData(),
        )

    def _start_processing(self) -> None:
        paths = [self.image_list.item(index).data(Qt.ItemDataRole.UserRole) for index in range(self.image_list.count())]
        if not paths:
            QMessageBox.warning(self, "No Images", "Add at least one supported image.")
            return
        destination = self.output_directory.text().strip()
        if not destination:
            QMessageBox.warning(self, "Missing Output Folder", "Choose an output folder.")
            return
        if self.operation.currentText() == "Crop" and self.preview.crop_box is None:
            QMessageBox.warning(self, "Crop Area Needed", "Drag on the preview to select a crop area first.")
            return
        settings = self._settings_for_batch()
        self._begin_operation(
            lambda progress, cancelled: self.service.process_batch(paths, destination, settings, progress, cancelled)
        )

    def _ensure_worker(self) -> None:
        if self._thread is not None:
            return
        self._thread = QThread(self)
        self._worker = ImageWorker()
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._processing_finished)
        self._worker.failed.connect(self._processing_failed)

    def _begin_operation(self, operation) -> None:
        if self._busy:
            return
        self._busy = True
        self.progress.setValue(0)
        self.status.setText("Processing images")
        self.run_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self._worker.set_operation(operation)
        self._thread.start()

    def _on_progress(self, value: int, message: str) -> None:
        self.progress.setValue(value)
        self.status.setText(message)

    def _cancel_processing(self) -> None:
        if self._worker:
            self._worker.cancel()

    def _processing_finished(self, report) -> None:
        self._busy = False
        self.run_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        if self._thread:
            self._thread.quit()
        self.results.clear()
        for result in report.results:
            if result.success:
                text = f"OK  {result.source.name} → {result.output.name} ({self._format_size(result.output_size)})"
                if result.message:
                    text += f" | {result.message}"
            else:
                text = f"FAILED  {result.source.name}: {result.message}"
            self.results.addItem(text)
        self.status.setText(f"Completed: {report.succeeded} succeeded, {report.failed} failed")
        QMessageBox.information(
            self,
            "Image Processing Complete",
            f"Processed {len(report.results)} image(s).\nSucceeded: {report.succeeded}\nFailed: {report.failed}",
        )

    def _processing_failed(self, message: str) -> None:
        self._busy = False
        self.run_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        if self._thread:
            self._thread.quit()
        self.status.setText("Failed: " + message)
        QMessageBox.critical(self, "Image Processing Failed", message)

    @staticmethod
    def _format_size(size: int) -> str:
        if size < 1024:
            return f"{size} B"
        if size < 1024 * 1024:
            return f"{size / 1024:.1f} KB"
        return f"{size / 1024 / 1024:.2f} MB"

    def closeEvent(self, event) -> None:
        if self._worker:
            self._worker.cancel()
        if self._thread:
            self._thread.quit()
            self._thread.wait(3000)
        super().closeEvent(event)
