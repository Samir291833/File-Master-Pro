from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.modules.zip_tools.services.zip_creator import ZipCreator
from app.modules.zip_tools.services.zip_extractor import ZipExtractor


class ZipWorker(QObject):
    progress = Signal(int, str)
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, operation=None) -> None:
        super().__init__()
        self.operation = operation
        self._cancelled = False

    def set_operation(self, operation) -> None:
        self.operation = operation
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def is_cancelled(self) -> bool:
        return self._cancelled

    def run(self) -> None:
        if self.operation is None:
            return
        try:
            result = self.operation(progress=self.progress.emit, cancelled=self.is_cancelled)
            self.finished.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class ZipPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._thread: QThread | None = None
        self._worker: ZipWorker | None = None
        self._busy = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)

        sections = QTabWidget()
        sections.addTab(self._build_maker(), "ZIP Maker")
        sections.addTab(self._build_extractor(), "ZIP Extractor")
        layout.addWidget(sections)

        self._current_progress: QProgressBar | None = None
        self._current_status: QLabel | None = None
        self._current_cancel_button: QPushButton | None = None
        self._current_workflow: str | None = None
        self._ensure_worker()

    def _build_maker(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        selection_row = QHBoxLayout()
        self.maker_list = QListWidget()
        self.maker_list.setMinimumHeight(150)
        selection_row.addWidget(self.maker_list, 1)

        selection_buttons = QVBoxLayout()
        add_files = QPushButton("Add Files")
        add_files.clicked.connect(self._add_maker_files)
        add_folder = QPushButton("Add Folder")
        add_folder.clicked.connect(self._add_maker_folder)
        remove_item = QPushButton("Remove")
        remove_item.clicked.connect(self._remove_maker_item)
        clear_items = QPushButton("Clear All")
        clear_items.clicked.connect(self._clear_maker_items)
        for button in (add_files, add_folder, remove_item, clear_items):
            selection_buttons.addWidget(button)
        selection_buttons.addStretch()
        selection_row.addLayout(selection_buttons)
        layout.addLayout(selection_row)

        form = QFormLayout()
        output_row = QHBoxLayout()
        self.maker_output_dir = QLineEdit()
        output_browse = QPushButton("Browse")
        output_browse.clicked.connect(self._browse_maker_output)
        output_row.addWidget(self.maker_output_dir, 1)
        output_row.addWidget(output_browse)
        form.addRow("Output folder:", output_row)

        self.maker_filename = QLineEdit()
        form.addRow("Archive filename:", self.maker_filename)

        self.compression = QComboBox()
        self.compression.addItems(["Low", "Medium", "High"])
        self.compression.setCurrentText("Medium")
        form.addRow("Compression:", self.compression)

        password_row = QHBoxLayout()
        self.password_enabled = QCheckBox("Enable password protection")
        self.password_enabled.toggled.connect(self._toggle_maker_password)
        password_row.addWidget(self.password_enabled)
        form.addRow("Security:", password_row)

        password_fields = QHBoxLayout()
        self.maker_password = QLineEdit()
        self.maker_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.maker_password.setEnabled(False)
        self.maker_password_confirm = QLineEdit()
        self.maker_password_confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self.maker_password_confirm.setEnabled(False)
        password_fields.addWidget(QLabel("Password"))
        password_fields.addWidget(self.maker_password)
        password_fields.addWidget(QLabel("Confirm"))
        password_fields.addWidget(self.maker_password_confirm)
        form.addRow("", password_fields)
        layout.addLayout(form)

        action_row = QHBoxLayout()
        self.maker_start = QPushButton("Create ZIP")
        self.maker_start.clicked.connect(self._start_maker)
        self.maker_cancel = QPushButton("Cancel")
        self.maker_cancel.setEnabled(False)
        self.maker_cancel.clicked.connect(self._cancel_operation)
        action_row.addWidget(self.maker_start)
        action_row.addWidget(self.maker_cancel)
        action_row.addStretch()
        layout.addLayout(action_row)

        self.maker_progress = QProgressBar()
        self.maker_progress.setRange(0, 100)
        self.maker_status = QLabel("Ready")
        layout.addWidget(self.maker_progress)
        layout.addWidget(self.maker_status)
        return page

    def _build_extractor(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        form = QFormLayout()
        archive_row = QHBoxLayout()
        self.extract_archive = QLineEdit()
        archive_browse = QPushButton("Browse")
        archive_browse.clicked.connect(self._browse_archive)
        archive_remove = QPushButton("Remove")
        archive_remove.clicked.connect(self._remove_archive)
        archive_row.addWidget(self.extract_archive, 1)
        archive_row.addWidget(archive_browse)
        archive_row.addWidget(archive_remove)
        form.addRow("ZIP archive:", archive_row)

        destination_row = QHBoxLayout()
        self.extract_destination = QLineEdit()
        destination_browse = QPushButton("Browse")
        destination_browse.clicked.connect(self._browse_destination)
        destination_row.addWidget(self.extract_destination, 1)
        destination_row.addWidget(destination_browse)
        form.addRow("Extract to:", destination_row)

        self.extract_password = QLineEdit()
        self.extract_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.extract_password.setPlaceholderText("Leave blank for an unencrypted archive")
        form.addRow("Password:", self.extract_password)
        layout.addLayout(form)

        action_row = QHBoxLayout()
        self.extract_start = QPushButton("Extract ZIP")
        self.extract_start.clicked.connect(self._start_extractor)
        self.extract_cancel = QPushButton("Cancel")
        self.extract_cancel.setEnabled(False)
        self.extract_cancel.clicked.connect(self._cancel_operation)
        action_row.addWidget(self.extract_start)
        action_row.addWidget(self.extract_cancel)
        action_row.addStretch()
        layout.addLayout(action_row)

        self.extract_progress = QProgressBar()
        self.extract_progress.setRange(0, 100)
        self.extract_status = QLabel("Ready")
        layout.addWidget(self.extract_progress)
        layout.addWidget(self.extract_status)
        layout.addStretch()
        return page

    def _toggle_maker_password(self, enabled: bool) -> None:
        self.maker_password.setEnabled(enabled)
        self.maker_password_confirm.setEnabled(enabled)
        if enabled:
            self.maker_password.setFocus()

    def _add_maker_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Select Files")
        for file in files:
            self._add_maker_path(file)

    def _add_maker_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Folder")
        if folder:
            self._add_maker_path(folder)

    def _add_maker_path(self, path: str) -> None:
        resolved = str(Path(path).resolve())
        existing = {self.maker_list.item(index).toolTip() for index in range(self.maker_list.count())}
        if resolved not in existing:
            self.maker_list.addItem(resolved)
            list_item = self.maker_list.item(self.maker_list.count() - 1)
            list_item.setText(Path(resolved).name)
            list_item.setToolTip(resolved)
        self._update_maker_filename()

    def _remove_maker_item(self) -> None:
        for item in self.maker_list.selectedItems():
            self.maker_list.takeItem(self.maker_list.row(item))
        self._update_maker_filename()

    def _clear_maker_items(self) -> None:
        self.maker_list.clear()
        self._update_maker_filename()

    def _update_maker_filename(self) -> None:
        count = self.maker_list.count()
        if count == 0:
            if not self.maker_filename.text():
                self.maker_filename.clear()
            return
        if count > 1:
            default_name = "one"
        else:
            path = Path(self.maker_list.item(0).toolTip())
            default_name = path.name if path.is_dir() else path.stem
        self.maker_filename.setText(default_name + ".zip")

    def _browse_maker_output(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Output Folder")
        if folder:
            self.maker_output_dir.setText(folder)

    def _browse_archive(self) -> None:
        archive, _ = QFileDialog.getOpenFileName(self, "Select ZIP Archive", "", "ZIP Archives (*.zip)")
        if archive:
            self.extract_archive.setText(archive)
            archive_path = Path(archive)
            self.extract_destination.setText(str(archive_path.parent / archive_path.stem))

    def _remove_archive(self) -> None:
        self.extract_archive.clear()
        self.extract_destination.clear()

    def _browse_destination(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Extraction Destination")
        if folder:
            self.extract_destination.setText(folder)

    def _selected_maker_paths(self) -> list[str]:
        return [self.maker_list.item(index).toolTip() for index in range(self.maker_list.count())]

    def _start_maker(self) -> None:
        selected = self._selected_maker_paths()
        if not selected:
            QMessageBox.warning(self, "No Selection", "Select at least one file or folder.")
            return

        output_dir = self.maker_output_dir.text().strip()
        filename = self.maker_filename.text().strip()
        if not output_dir:
            QMessageBox.warning(self, "Missing Output", "Select an output folder.")
            return
        if not filename:
            QMessageBox.warning(self, "Missing Filename", "Enter an archive filename.")
            return

        if not filename.lower().endswith(".zip"):
            filename += ".zip"
            self.maker_filename.setText(filename)
        output = Path(output_dir).expanduser() / filename

        password = None
        if self.password_enabled.isChecked():
            password = self.maker_password.text()
            confirm = self.maker_password_confirm.text()
            if not password:
                QMessageBox.warning(self, "Missing Password", "Enter and confirm a password.")
                return
            if password != confirm:
                QMessageBox.warning(self, "Password Mismatch", "The passwords do not match.")
                return

        if output.exists():
            answer = QMessageBox.question(
                self,
                "Overwrite Archive",
                f"The archive already exists:\n{output}\n\nOverwrite it?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        if output.exists():
            output.unlink()

        creator = ZipCreator()
        operation = lambda progress, cancelled: creator.create(
            selected,
            output,
            self.compression.currentText(),
            password,
            progress,
            cancelled,
        )
        self._begin_operation(operation, self.maker_progress, self.maker_status, self.maker_cancel, "maker")

    def _start_extractor(self) -> None:
        archive_text = self.extract_archive.text().strip()
        destination_text = self.extract_destination.text().strip()
        if not archive_text:
            QMessageBox.warning(self, "Missing Archive", "Select a ZIP archive.")
            return
        if not destination_text:
            QMessageBox.warning(self, "Missing Destination", "Select an extraction destination.")
            return

        archive = Path(archive_text).expanduser()
        destination = Path(destination_text).expanduser()
        if not archive.is_file():
            QMessageBox.warning(self, "Invalid Archive", "The selected archive no longer exists.")
            return

        overwrite = False
        if destination.exists():
            answer = QMessageBox.question(
                self,
                "Existing Destination",
                f"The destination already exists:\n{destination}\n\nAllow overwriting existing files?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer == QMessageBox.StandardButton.Yes:
                overwrite = True

        extractor = ZipExtractor()
        password = self.extract_password.text() or None
        operation = lambda progress, cancelled: extractor.extract(
            archive,
            destination,
            password,
            overwrite,
            progress,
            cancelled,
        )
        self._begin_operation(operation, self.extract_progress, self.extract_status, self.extract_cancel, "extractor")

    def _ensure_worker(self) -> None:
        if self._thread is not None:
            return
        self._thread = QThread(self)
        self._worker = ZipWorker()
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._thread.finished.connect(self._thread_finished)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._operation_finished)
        self._worker.failed.connect(self._operation_failed)

    def _begin_operation(self, operation, progress: QProgressBar, status: QLabel, cancel_button: QPushButton, workflow: str) -> None:
        if self._busy:
            return
        if self._thread is None or self._worker is None:
            self._ensure_worker()
        if self._thread is None or self._worker is None:
            return

        self._busy = True
        self._current_progress = progress
        self._current_status = status
        self._current_cancel_button = cancel_button
        self._current_workflow = workflow
        progress.setValue(0)
        status.setText("Processing")
        cancel_button.setEnabled(True)
        self.maker_start.setEnabled(False)
        self.extract_start.setEnabled(False)

        self._worker.set_operation(operation)
        self._thread.start()

    def _on_progress(self, value: int, message: str) -> None:
        if self._current_progress:
            self._current_progress.setValue(value)
        if self._current_status:
            self._current_status.setText(message)

    def _cancel_operation(self) -> None:
        if self._worker:
            self._worker.cancel()

    def _thread_finished(self) -> None:
        self._busy = False

    def _operation_finished(self, result: object) -> None:
        status = self._current_status
        cancel_button = self._current_cancel_button
        workflow = self._current_workflow
        if status:
            status.setText("Completed: " + str(result))
        if cancel_button:
            cancel_button.setEnabled(False)
        self.maker_start.setEnabled(True)
        self.extract_start.setEnabled(True)
        if self._thread:
            self._thread.quit()

        if workflow == "maker":
            QMessageBox.information(self, "Creation Complete", "ZIP creation completed successfully.")
            self._reset_maker()
        elif workflow == "extractor":
            QMessageBox.information(self, "Extraction Complete", "ZIP extraction completed successfully.")
            self._reset_extractor()

    def _operation_failed(self, message: str) -> None:
        status = self._current_status
        cancel_button = self._current_cancel_button
        if status:
            status.setText("Failed: " + message)
        if cancel_button:
            cancel_button.setEnabled(False)
        self.maker_start.setEnabled(True)
        self.extract_start.setEnabled(True)
        if self._thread:
            self._thread.quit()

    def _reset_maker(self) -> None:
        self.maker_list.clear()
        self.maker_output_dir.clear()
        self.maker_filename.clear()
        self.compression.setCurrentText("Medium")
        self.password_enabled.setChecked(False)
        self.maker_password.clear()
        self.maker_password_confirm.clear()
        self.maker_progress.setValue(0)
        self.maker_status.setText("Ready")
        self.maker_cancel.setEnabled(False)

    def _reset_extractor(self) -> None:
        self.extract_archive.clear()
        self.extract_destination.clear()
        self.extract_password.clear()
        self.extract_progress.setValue(0)
        self.extract_status.setText("Ready")
        self.extract_cancel.setEnabled(False)

    def closeEvent(self, event) -> None:
        if self._worker:
            self._worker.cancel()
        if self._thread:
            self._thread.quit()
            self._thread.wait(3000)
        super().closeEvent(event)
