from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.modules.file_converter.services.file_converter_service import (
    FileConverterService,
    UnsupportedConversionError,
)


class ConverterWorker(QObject):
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


class FileConverterPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.service = FileConverterService()
        self._thread: QThread | None = None
        self._worker: ConverterWorker | None = None
        self._busy = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        input_row = QHBoxLayout()
        self.input_file = QLineEdit()
        self.input_file.setReadOnly(True)
        browse_input = QPushButton("Select File")
        browse_input.clicked.connect(self._browse_input)
        input_row.addWidget(self.input_file, 1)
        input_row.addWidget(browse_input)
        layout.addWidget(QLabel("Input file"))
        layout.addLayout(input_row)

        format_row = QHBoxLayout()
        format_row.addWidget(QLabel("Detected format:"))
        self.detected_format = QLabel("None")
        format_row.addWidget(self.detected_format)
        format_row.addStretch()
        format_row.addWidget(QLabel("Convert to:"))
        self.output_format = QComboBox()
        format_row.addWidget(self.output_format, 1)
        layout.addLayout(format_row)

        output_row = QHBoxLayout()
        self.output_file = QLineEdit()
        browse_output = QPushButton("Choose Save File")
        browse_output.clicked.connect(self._browse_output)
        output_row.addWidget(self.output_file, 1)
        output_row.addWidget(browse_output)
        layout.addWidget(QLabel("Output file"))
        layout.addLayout(output_row)

        action_row = QHBoxLayout()
        self.convert_button = QPushButton("Convert File")
        self.convert_button.clicked.connect(self._start_conversion)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._cancel_operation)
        action_row.addWidget(self.convert_button)
        action_row.addWidget(self.cancel_button)
        action_row.addStretch()
        layout.addLayout(action_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        layout.addWidget(self.progress)
        self.status = QLabel("Ready")
        layout.addWidget(self.status)
        layout.addStretch()
        self._ensure_worker()

    def _browse_input(self) -> None:
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            "Select File to Convert",
            "",
            "Supported files (*.txt *.html *.htm *.doc *.docx *.odt *.rtf *.pdf *.png *.jpg *.jpeg *.bmp *.tif *.tiff *.gif *.webp *.ico *.ppm *.mp3 *.wav *.flac *.aac *.m4a *.ogg *.opus *.mp4 *.mkv *.avi *.mov *.webm *.mpg *.mpeg)",
        )
        if not file_name:
            return
        self.input_file.setText(file_name)
        try:
            detected = self.service.detect_format(file_name)
            self.detected_format.setText(detected)
            outputs = self.service.compatible_outputs(file_name)
            self.output_format.clear()
            self.output_format.addItems(outputs)
            source = Path(file_name)
            if outputs:
                self.output_file.setText(str(source.with_suffix("." + outputs[0].lower())))
            self.status.setText("Ready")
        except UnsupportedConversionError as exc:
            self.output_format.clear()
            self.output_file.clear()
            self.detected_format.setText("Unknown")
            self.status.setText("Unsupported: " + str(exc))

    def _browse_output(self) -> None:
        output_format = self.output_format.currentText().lower()
        if not output_format:
            QMessageBox.warning(self, "Missing Output Format", "Select a compatible output format first.")
            return
        input_text = self.input_file.text().strip()
        default_name = ""
        if input_text:
            default_name = str(Path(input_text).with_suffix("." + output_format))
        file_name, _ = QFileDialog.getSaveFileName(
            self,
            "Save Converted File",
            default_name,
            f"{output_format.upper()} files (*.{output_format})",
        )
        if file_name:
            self.output_file.setText(file_name)

    def _start_conversion(self) -> None:
        input_text = self.input_file.text().strip()
        output_text = self.output_file.text().strip()
        output_format = self.output_format.currentText()
        if not input_text:
            QMessageBox.warning(self, "Missing Input", "Select an input file.")
            return
        if not output_format:
            QMessageBox.warning(self, "Missing Output Format", "Select a compatible output format.")
            return
        if not output_text:
            QMessageBox.warning(self, "Missing Output", "Choose an output file.")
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

        operation = lambda progress, cancelled: self.service.convert(
            input_text,
            output,
            output_format,
            progress,
            cancelled,
        )
        self._begin_operation(operation)

    def _ensure_worker(self) -> None:
        if self._thread is not None:
            return
        self._thread = QThread(self)
        self._worker = ConverterWorker()
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._operation_finished)
        self._worker.failed.connect(self._operation_failed)

    def _begin_operation(self, operation) -> None:
        if self._busy:
            return
        if self._thread is None or self._worker is None:
            self._ensure_worker()
        if self._thread is None or self._worker is None:
            return
        self._busy = True
        self.progress.setValue(0)
        self.status.setText("Processing")
        self.cancel_button.setEnabled(True)
        self.convert_button.setEnabled(False)
        self._worker.set_operation(operation)
        self._thread.start()

    def _on_progress(self, value: int, message: str) -> None:
        self.progress.setValue(value)
        self.status.setText(message)

    def _cancel_operation(self) -> None:
        if self._worker:
            self._worker.cancel()

    def _operation_finished(self, result: object) -> None:
        self._busy = False
        self.progress.setValue(100)
        self.status.setText("Conversion completed successfully")
        self.cancel_button.setEnabled(False)
        self.convert_button.setEnabled(True)
        if self._thread:
            self._thread.quit()
        QMessageBox.information(self, "Conversion Complete", f"Conversion completed successfully:\n{result}")
        self._reset_converter()

    def _operation_failed(self, message: str) -> None:
        self._busy = False
        self.cancel_button.setEnabled(False)
        self.convert_button.setEnabled(True)
        self.status.setText("Failed: " + message)
        if self._thread:
            self._thread.quit()
        QMessageBox.critical(self, "Conversion Failed", message)

    def _reset_converter(self) -> None:
        self.input_file.clear()
        self.detected_format.setText("None")
        self.output_format.clear()
        self.output_file.clear()
        self.progress.setValue(0)
        self.status.setText("Ready")

    def closeEvent(self, event) -> None:
        if self._worker:
            self._worker.cancel()
        if self._thread:
            self._thread.quit()
            self._thread.wait(3000)
        super().closeEvent(event)
