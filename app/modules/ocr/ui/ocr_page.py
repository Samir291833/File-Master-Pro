from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.modules.ocr.services.ocr_engine import TesseractNotFoundError, available_languages
from app.modules.ocr.services.ocr_service import OCRService, UnsupportedOCRInputError


LANGUAGE_NAMES = {
    "eng": "English",
    "spa": "Spanish",
    "fra": "French",
    "deu": "German",
    "jpn": "Japanese",
}


class OCRWorker(QObject):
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
            result = self.operation(progress=self.progress.emit, cancelled=lambda: self._cancelled)
            self.finished.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class OCRPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.service = OCRService()
        self._thread: QThread | None = None
        self._worker: OCRWorker | None = None
        self._busy = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        input_row = QHBoxLayout()
        self.input_file = QLineEdit()
        self.input_file.setReadOnly(True)
        browse_input = QPushButton("Select Image or PDF")
        browse_input.clicked.connect(self._browse_input)
        input_row.addWidget(self.input_file, 1)
        input_row.addWidget(browse_input)
        layout.addWidget(QLabel("Input file"))
        layout.addLayout(input_row)

        options_row = QHBoxLayout()
        options_row.addWidget(QLabel("Language:"))
        self.language = QComboBox()
        for code in available_languages():
            self.language.addItem(LANGUAGE_NAMES[code], code)
        options_row.addWidget(self.language)

        self.auto_language = QCheckBox("Automatic language detection")
        options_row.addWidget(self.auto_language)

        self.preprocess = QCheckBox("Pre-process image (improves accuracy)")
        options_row.addWidget(self.preprocess)
        options_row.addStretch()
        layout.addLayout(options_row)

        output_row = QHBoxLayout()
        output_row.addWidget(QLabel("Save extracted text as:"))
        self.output_format = QComboBox()
        self.output_format.addItems(["TXT", "PDF", "DOCX"])
        output_row.addWidget(self.output_format)

        self.output_file = QLineEdit()
        choose_output = QPushButton("Choose Save File")
        choose_output.clicked.connect(self._browse_output)
        output_row.addWidget(self.output_file, 1)
        output_row.addWidget(choose_output)
        layout.addLayout(output_row)

        preview_header = QHBoxLayout()
        preview_header.addWidget(QLabel("Extracted Text Preview"))
        preview_header.addStretch()
        layout.addLayout(preview_header)

        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setPlaceholderText("Extracted text will appear here.")
        self.preview.setMinimumHeight(220)
        layout.addWidget(self.preview, 1)

        action_row = QHBoxLayout()
        self.extract_button = QPushButton("Extract Text")
        self.extract_button.clicked.connect(self._start_ocr)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._cancel_operation)
        action_row.addWidget(self.extract_button)
        action_row.addWidget(self.cancel_button)
        action_row.addStretch()
        layout.addLayout(action_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        layout.addWidget(self.progress)

        self.status = QLabel("Ready")
        layout.addWidget(self.status)

        self._ensure_worker()

    def _browse_input(self) -> None:
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            "Select Image or PDF",
            "",
            "Images and PDFs (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp *.pdf)",
        )
        if not file_name:
            return
        self.input_file.setText(file_name)
        source = Path(file_name)
        suffix = source.suffix.lower()
        if suffix not in {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp", ".pdf"}:
            QMessageBox.warning(self, "Unsupported Input", "Select PNG, JPG, JPEG, BMP, TIFF, WebP, or PDF.")
            self.input_file.clear()
            return
        output_format = self.output_format.currentText().lower()
        self.output_file.setText(str(source.with_suffix("." + output_format)))
        self.preview.clear()
        self.status.setText("Ready")

    def _browse_output(self) -> None:
        output_format = self.output_format.currentText().lower()
        input_text = self.input_file.text().strip()
        default_name = ""
        if input_text:
            default_name = str(Path(input_text).with_suffix("." + output_format))
        file_name, _ = QFileDialog.getSaveFileName(
            self,
            "Save Extracted Text",
            default_name,
            f"{output_format.upper()} files (*.{output_format})",
        )
        if file_name:
            self.output_file.setText(file_name)

    def _start_ocr(self) -> None:
        input_text = self.input_file.text().strip()
        output_text = self.output_file.text().strip()
        if not input_text:
            QMessageBox.warning(self, "Missing Input", "Select an image or PDF file.")
            return
        if not output_text:
            QMessageBox.warning(self, "Missing Output", "Choose an output file.")
            return

        language = self.language.currentData() or "eng"
        operation = lambda progress, cancelled: self.service.extract_text(
            input_text,
            language,
            self.auto_language.isChecked(),
            self.preprocess.isChecked(),
            progress,
            cancelled,
        )
        self._begin_operation(operation, output_text, self.output_format.currentText())

    def _ensure_worker(self) -> None:
        if self._thread is not None:
            return
        self._thread = QThread(self)
        self._worker = OCRWorker()
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._extraction_finished)
        self._worker.failed.connect(self._extraction_failed)

    def _begin_operation(self, operation, output_text: str, output_format: str) -> None:
        if self._busy:
            return
        if self._thread is None or self._worker is None:
            self._ensure_worker()
        if self._thread is None or self._worker is None:
            return

        output = Path(output_text)
        if output.exists():
            answer = QMessageBox.question(
                self,
                "Overwrite Output",
                f"The output file already exists:\n{output}\n\nOverwrite it?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        self._pending_output = output
        self._pending_format = output_format
        self._busy = True
        self.progress.setValue(0)
        self.status.setText("Processing")
        self.cancel_button.setEnabled(True)
        self.extract_button.setEnabled(False)
        self._worker.set_operation(operation)
        self._thread.start()

    def _on_progress(self, value: int, message: str) -> None:
        self.progress.setValue(value)
        self.status.setText(message)

    def _cancel_operation(self) -> None:
        if self._worker:
            self._worker.cancel()

    def _extraction_finished(self, text: str) -> None:
        self._busy = False
        self.preview.setPlainText(text)
        self.progress.setValue(100)
        self.cancel_button.setEnabled(False)
        self.extract_button.setEnabled(True)
        if self._thread:
            self._thread.quit()

        if not text:
            QMessageBox.warning(self, "No Text Found", "No recognizable text was found in the selected file.")
            return

        try:
            output = self.service.save_text(text, self._pending_output, self._pending_format)
            self.status.setText("Text extracted and saved successfully")
            QMessageBox.information(self, "OCR Complete", f"Text extraction completed successfully:\n{output}")
            self._reset_ocr()
        except Exception as exc:
            self.status.setText("Failed: " + str(exc))
            QMessageBox.critical(self, "OCR Save Failed", str(exc))

    def _extraction_failed(self, message: str) -> None:
        self._busy = False
        self.cancel_button.setEnabled(False)
        self.extract_button.setEnabled(True)
        self.status.setText("Failed: " + message)
        if self._thread:
            self._thread.quit()
        QMessageBox.critical(self, "OCR Failed", message)

    def _reset_ocr(self) -> None:
        self.input_file.clear()
        self.output_file.clear()
        self.output_format.setCurrentText("TXT")
        self.preview.clear()
        self.progress.setValue(0)
        self.status.setText("Ready")

    def closeEvent(self, event) -> None:
        if self._worker:
            self._worker.cancel()
        if self._thread:
            self._thread.quit()
            self._thread.wait(3000)
        super().closeEvent(event)
