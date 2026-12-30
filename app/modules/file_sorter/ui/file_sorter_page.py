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
    QListWidget,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.modules.file_sorter.services.file_sorter_service import FileSorterService, SORT_METHODS


class SortWorker(QObject):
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


class FileSorterPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._thread: QThread | None = None
        self._worker: SortWorker | None = None
        self._busy = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        source_row = QHBoxLayout()
        self.source_directory = QLineEdit()
        self.source_directory.setReadOnly(True)
        source_browse = QPushButton("Select Folder")
        source_browse.clicked.connect(self._browse_source)
        source_row.addWidget(self.source_directory, 1)
        source_row.addWidget(source_browse)
        layout.addWidget(QLabel("Directory to organize"))
        layout.addLayout(source_row)

        options_row = QHBoxLayout()
        self.sorting_method = QComboBox()
        self.sorting_method.addItems(list(SORT_METHODS))
        options_row.addWidget(QLabel("Sorting method:"))
        options_row.addWidget(self.sorting_method, 1)
        layout.addLayout(options_row)

        self.category_folders = QCheckBox("Create separate folders for each category")
        self.category_folders.setChecked(True)
        layout.addWidget(self.category_folders)

        self.move_files = QCheckBox("Move files instead of copying")
        self.move_files.toggled.connect(self._update_copy_destination)
        layout.addWidget(self.move_files)

        self.destination_label = QLabel("Copy destination")
        destination_row = QHBoxLayout()
        self.destination_directory = QLineEdit()
        self.destination_browse = QPushButton("Browse")
        self.destination_browse.clicked.connect(self._browse_destination)
        destination_row.addWidget(self.destination_directory, 1)
        destination_row.addWidget(self.destination_browse)
        layout.addWidget(self.destination_label)
        layout.addLayout(destination_row)

        preview_row = QHBoxLayout()
        preview_column = QVBoxLayout()
        preview_column.addWidget(QLabel("Files found"))
        self.file_preview = QListWidget()
        self.file_preview.setMinimumHeight(150)
        preview_column.addWidget(self.file_preview, 1)
        preview_row.addLayout(preview_column, 1)

        action_column = QVBoxLayout()
        self.scan_button = QPushButton("Scan Directory")
        self.scan_button.clicked.connect(self._scan_directory)
        self.start_button = QPushButton("Start Sorting")
        self.start_button.clicked.connect(self._start_sorting)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._cancel_operation)
        action_column.addWidget(self.scan_button)
        action_column.addWidget(self.start_button)
        action_column.addWidget(self.cancel_button)
        action_column.addStretch()
        preview_row.addLayout(action_column)
        layout.addLayout(preview_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        layout.addWidget(self.progress)

        self.status = QLabel("Ready")
        layout.addWidget(self.status)

        self.processed_label = QLabel("Processed: 0")
        self.organized_label = QLabel("Organized: 0")
        self.failed_label = QLabel("Failed: 0")
        report_row = QHBoxLayout()
        report_row.addWidget(self.processed_label)
        report_row.addWidget(self.organized_label)
        report_row.addWidget(self.failed_label)
        report_row.addStretch()
        layout.addLayout(report_row)

        self._update_copy_destination()
        self._ensure_worker()

    def _update_copy_destination(self) -> None:
        move_mode = self.move_files.isChecked()
        self.destination_label.setVisible(not move_mode)
        self.destination_directory.setVisible(not move_mode)
        self.destination_browse.setVisible(not move_mode)

    def _browse_source(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Directory to Organize")
        if folder:
            self.source_directory.setText(folder)
            self._scan_directory()

    def _browse_destination(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Copy Destination")
        if folder:
            self.destination_directory.setText(folder)

    def _scan_directory(self) -> None:
        source_text = self.source_directory.text().strip()
        if not source_text:
            return
        source = Path(source_text)
        if not source.is_dir():
            QMessageBox.warning(self, "Invalid Directory", "The selected directory no longer exists.")
            return

        files = sorted((path for path in source.rglob("*") if path.is_file()), key=lambda path: str(path).lower())
        self.file_preview.clear()
        for file_path in files:
            self.file_preview.addItem(str(file_path.relative_to(source)))
        self.status.setText(f"Found {len(files)} file(s)")
        self.processed_label.setText(f"Processed: {len(files)}")
        self.organized_label.setText("Organized: 0")
        self.failed_label.setText("Failed: 0")

    def _start_sorting(self) -> None:
        source_text = self.source_directory.text().strip()
        if not source_text:
            QMessageBox.warning(self, "Missing Directory", "Select a directory to organize.")
            return

        source = Path(source_text)
        if not source.is_dir():
            QMessageBox.warning(self, "Invalid Directory", "The selected directory no longer exists.")
            return

        move_files = self.move_files.isChecked()
        destination_text = self.destination_directory.text().strip()
        destination = destination_text if destination_text else None
        if not move_files and not destination:
            QMessageBox.warning(self, "Missing Destination", "Select a destination for the organized copy.")
            return

        overwrite = False
        if not move_files and destination:
            output = Path(destination).expanduser().resolve() / source.name
            if output.exists():
                answer = QMessageBox.question(
                    self,
                    "Overwrite Copy",
                    f"The copy destination already exists:\n{output}\n\nReplace it?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return
                overwrite = True

        service = FileSorterService()
        operation = lambda progress, cancelled: service.sort_directory(
            source,
            self.sorting_method.currentText(),
            self.category_folders.isChecked(),
            move_files,
            destination,
            overwrite,
            progress,
            cancelled,
        )
        self._begin_operation(operation)

    def _ensure_worker(self) -> None:
        if self._thread is not None:
            return
        self._thread = QThread(self)
        self._worker = SortWorker()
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
        self.start_button.setEnabled(False)
        self.scan_button.setEnabled(False)
        self._worker.set_operation(operation)
        self._thread.start()

    def _on_progress(self, value: int, message: str) -> None:
        self.progress.setValue(value)
        self.status.setText(message)

    def _cancel_operation(self) -> None:
        if self._worker:
            self._worker.cancel()

    def _operation_finished(self, report) -> None:
        self._busy = False
        self.progress.setValue(100)
        self.cancel_button.setEnabled(False)
        self.start_button.setEnabled(True)
        self.scan_button.setEnabled(True)
        self.processed_label.setText(f"Processed: {report.processed}")
        self.organized_label.setText(f"Organized: {report.organized}")
        self.failed_label.setText(f"Failed: {report.failed}")
        if report.errors:
            details = "\n".join(report.errors[:10])
            self.status.setText(f"Completed with {report.failed} error(s)")
            QMessageBox.warning(self, "Sorting Completed with Errors", details)
        else:
            self.status.setText("Sorting completed successfully")
            QMessageBox.information(self, "Sorting Complete", "File sorting completed successfully.")
            self._reset_sorter()
        if self._thread:
            self._thread.quit()

    def _reset_sorter(self) -> None:
        self.source_directory.clear()
        self.destination_directory.clear()
        self.sorting_method.setCurrentIndex(0)
        self.category_folders.setChecked(True)
        self.move_files.setChecked(False)
        self.file_preview.clear()
        self.progress.setValue(0)
        self.status.setText("Ready")
        self.processed_label.setText("Processed: 0")
        self.organized_label.setText("Organized: 0")
        self.failed_label.setText("Failed: 0")

    def _operation_failed(self, message: str) -> None:
        self._busy = False
        self.cancel_button.setEnabled(False)
        self.start_button.setEnabled(True)
        self.scan_button.setEnabled(True)
        self.status.setText("Failed: " + message)
        if self._thread:
            self._thread.quit()
        QMessageBox.critical(self, "Sorting Failed", message)

    def closeEvent(self, event) -> None:
        if self._worker:
            self._worker.cancel()
        if self._thread:
            self._thread.quit()
            self._thread.wait(3000)
        super().closeEvent(event)
