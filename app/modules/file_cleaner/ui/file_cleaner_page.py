from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QObject, QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.modules.file_cleaner.services.file_cleaner_service import (
    CleanReport,
    CleanerItem,
    FileCleanerService,
    ScanReport,
)


class CleanerWorker(QObject):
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


class FileCleanerPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.service = FileCleanerService()
        self._thread: QThread | None = None
        self._worker: CleanerWorker | None = None
        self._busy = False
        self._scan_report: ScanReport | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)

        source_row = QHBoxLayout()
        self.source_directory = QLineEdit()
        self.source_directory.setReadOnly(True)
        source_browse = QPushButton("Select Folder")
        source_browse.clicked.connect(self._browse_source)
        source_row.addWidget(self.source_directory, 1)
        source_row.addWidget(source_browse)
        layout.addWidget(QLabel("Directory to scan"))
        layout.addLayout(source_row)

        criteria_row = QHBoxLayout()
        self.temporary = QCheckBox("Temporary files")
        self.duplicates = QCheckBox("Duplicate files")
        self.older = QCheckBox("Files older than")
        self.old_days = QSpinBox()
        self.old_days.setRange(1, 36500)
        self.old_days.setValue(30)
        self.larger = QCheckBox("Files larger than")
        self.large_mb = QSpinBox()
        self.large_mb.setRange(1, 1048576)
        self.large_mb.setValue(100)
        self.empty_dirs = QCheckBox("Empty directories")
        for widget in (self.temporary, self.duplicates, self.older, self.old_days, self.larger, self.large_mb, self.empty_dirs):
            criteria_row.addWidget(widget)
        criteria_row.addStretch()
        layout.addLayout(criteria_row)

        pattern_row = QHBoxLayout()
        pattern_row.addWidget(QLabel("Custom temporary patterns:"))
        self.custom_patterns = QLineEdit()
        self.custom_patterns.setPlaceholderText("Example: *.cache, *.old, backup*")
        pattern_row.addWidget(self.custom_patterns, 1)
        layout.addLayout(pattern_row)

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("Search:"))
        self.search = QLineEdit()
        self.search.textChanged.connect(self._apply_filters)
        filter_row.addWidget(self.search, 1)
        filter_row.addWidget(QLabel("Category:"))
        self.category_filter = QComboBox()
        self.category_filter.addItems(["All", "Temporary", "Older", "Large", "Duplicate", "Empty Directory"])
        self.category_filter.currentTextChanged.connect(self._apply_filters)
        filter_row.addWidget(self.category_filter)
        layout.addLayout(filter_row)

        table_actions = QHBoxLayout()
        self.select_duplicates = QPushButton("Select Duplicates")
        self.select_duplicates.clicked.connect(self._select_duplicates)
        self.select_all = QPushButton("Select All")
        self.select_all.clicked.connect(self._select_all)
        self.clear_selection = QPushButton("Clear Selection")
        self.clear_selection.clicked.connect(self._clear_selection)
        self.export_csv = QPushButton("Export CSV")
        self.export_csv.clicked.connect(self._export_csv)
        for button in (self.select_duplicates, self.select_all, self.clear_selection, self.export_csv):
            table_actions.addWidget(button)
        table_actions.addStretch()
        layout.addLayout(table_actions)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["", "Name", "Category", "Type", "Size", "Modified", "Full Path"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 1)

        mode_row = QHBoxLayout()
        self.separate_folder = QCheckBox("Create separate retained-files folder")
        self.separate_folder.toggled.connect(self._update_destination_visibility)
        mode_row.addWidget(self.separate_folder)
        mode_row.addWidget(QLabel("Destination:"))
        self.destination_directory = QLineEdit()
        destination_browse = QPushButton("Browse")
        destination_browse.clicked.connect(self._browse_destination)
        self.destination_browse = destination_browse
        mode_row.addWidget(self.destination_directory, 1)
        mode_row.addWidget(destination_browse)
        layout.addLayout(mode_row)

        action_row = QHBoxLayout()
        self.scan_button = QPushButton("Scan Directory")
        self.scan_button.clicked.connect(self._start_scan)
        self.clean_button = QPushButton("Clean Selected")
        self.clean_button.clicked.connect(self._start_clean)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._cancel_operation)
        action_row.addWidget(self.scan_button)
        action_row.addWidget(self.clean_button)
        action_row.addWidget(self.cancel_button)
        action_row.addStretch()
        layout.addLayout(action_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        layout.addWidget(self.progress)

        self.status = QLabel("Ready")
        layout.addWidget(self.status)

        report_row = QHBoxLayout()
        self.processed_label = QLabel("Processed: 0")
        self.successful_label = QLabel("Successful: 0")
        self.failed_label = QLabel("Failed: 0")
        self.recovered_label = QLabel("Recycle Bin size: 0 B")
        for label in (self.processed_label, self.successful_label, self.failed_label, self.recovered_label):
            report_row.addWidget(label)
        report_row.addStretch()
        layout.addLayout(report_row)

        self._update_destination_visibility()
        self._ensure_worker()

    def _browse_source(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Directory to Scan")
        if folder:
            self.source_directory.setText(folder)

    def _browse_destination(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Retained-Files Destination")
        if folder:
            self.destination_directory.setText(folder)

    def _update_destination_visibility(self) -> None:
        enabled = self.separate_folder.isChecked()
        self.destination_directory.setEnabled(enabled)
        self.destination_browse.setEnabled(enabled)

    def _start_scan(self) -> None:
        source_text = self.source_directory.text().strip()
        if not source_text:
            QMessageBox.warning(self, "Missing Directory", "Select a directory to scan.")
            return

        source = Path(source_text)
        if not source.is_dir():
            QMessageBox.warning(self, "Invalid Directory", "The selected directory no longer exists.")
            return

        operation = lambda progress, cancelled: self.service.scan(
            source,
            self.temporary.isChecked(),
            self.duplicates.isChecked(),
            self.old_days.value() if self.older.isChecked() else None,
            float(self.large_mb.value()) if self.larger.isChecked() else None,
            self.empty_dirs.isChecked(),
            self.custom_patterns.text(),
            progress,
            cancelled,
        )
        self._begin_operation(operation, "scan")

    def _selected_items(self) -> list[CleanerItem]:
        if self._scan_report is None:
            return []
        selected: list[CleanerItem] = []
        lookup: dict[tuple[str, str], CleanerItem] = {}
        for item in self._scan_report.items:
            lookup[(str(item.path), item.category)] = item
        for directory in self._scan_report.empty_directories:
            lookup[(str(directory), "Empty Directory")] = CleanerItem(directory, "Empty Directory", 0, 0)

        for row in range(self.table.rowCount()):
            checkbox = self.table.cellWidget(row, 0)
            if checkbox is not None and isinstance(checkbox, QCheckBox) and checkbox.isChecked():
                full_path = self.table.item(row, 6).text()
                category = self.table.item(row, 2).text()
                item = lookup.get((full_path, category))
                if item:
                    selected.append(item)
        return selected

    def _start_clean(self) -> None:
        selected = self._selected_items()
        if not selected:
            QMessageBox.warning(self, "Nothing Selected", "Select at least one scan result to clean.")
            return

        if self.separate_folder.isChecked():
            destination = self.destination_directory.text().strip()
            if not destination:
                QMessageBox.warning(self, "Missing Destination", "Select a destination for retained files.")
                return
            action = "create a retained-files copy and leave the source directory untouched"
        else:
            destination = None
            action = "move all selected files to the Windows Recycle Bin"

        answer = QMessageBox.question(
            self,
            "Confirm Cleaning",
            f"The operation will {action}.\n\nContinue with {len(selected)} selected result(s)?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        source = self.source_directory.text().strip()
        operation = lambda progress, cancelled: self.service.clean_selected(
            source,
            selected,
            self.separate_folder.isChecked(),
            destination,
            progress,
            cancelled,
        )
        self._begin_operation(operation, "clean")

    def _ensure_worker(self) -> None:
        if self._thread is not None:
            return
        self._thread = QThread(self)
        self._worker = CleanerWorker()
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._operation_finished)
        self._worker.failed.connect(self._operation_failed)

    def _begin_operation(self, operation, operation_type: str) -> None:
        if self._busy:
            return
        if self._thread is None or self._worker is None:
            self._ensure_worker()
        if self._thread is None or self._worker is None:
            return

        self._operation_type = operation_type
        self._busy = True
        self.progress.setValue(0)
        self.status.setText("Processing")
        self.cancel_button.setEnabled(True)
        self.scan_button.setEnabled(False)
        self.clean_button.setEnabled(False)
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
        self.cancel_button.setEnabled(False)
        self.scan_button.setEnabled(True)
        self.clean_button.setEnabled(True)
        if self._thread:
            self._thread.quit()

        if self._operation_type == "scan":
            report = result
            self._scan_report = report
            self._populate_table(report)
            self.status.setText(f"Scan completed: {len(report.items)} result(s)")
        else:
            report = result
            self.processed_label.setText(f"Processed: {report.processed}")
            self.successful_label.setText(f"Successful: {report.successful}")
            self.failed_label.setText(f"Failed: {report.failed}")
            self.recovered_label.setText(f"Recycle Bin size: {self._format_size(report.recovered_bytes)}")
            if report.errors:
                self.status.setText(f"Cleaned with {report.failed} error(s)")
                QMessageBox.warning(self, "Cleaning Completed with Errors", "\n".join(report.errors[:10]))
            else:
                self.status.setText("Cleaning completed successfully")
                QMessageBox.information(self, "Cleaning Complete", "File cleaning completed successfully.")

    def _operation_failed(self, message: str) -> None:
        self._busy = False
        self.cancel_button.setEnabled(False)
        self.scan_button.setEnabled(True)
        self.clean_button.setEnabled(True)
        self.status.setText("Failed: " + message)
        if self._thread:
            self._thread.quit()
        QMessageBox.critical(self, "File Cleaner Failed", message)

    def _populate_table(self, report: ScanReport) -> None:
        rows: list[tuple[CleanerItem, str]] = [(item, item.category) for item in report.items]
        for directory in report.empty_directories:
            rows.append((CleanerItem(directory, "Empty Directory", 0, 0), "Empty Directory"))

        self.table.setRowCount(len(rows))
        for row, (item, category) in enumerate(rows):
            checkbox = QCheckBox()
            self.table.setCellWidget(row, 0, checkbox)
            self.table.setItem(row, 1, QTableWidgetItem(item.path.name))
            self.table.setItem(row, 2, QTableWidgetItem(category))
            file_type = "Directory" if category == "Empty Directory" else (item.path.suffix.lower() or "File")
            self.table.setItem(row, 3, QTableWidgetItem(file_type))
            self.table.setItem(row, 4, QTableWidgetItem(self._format_size(item.size)))
            modified = "" if item.modified == 0 else __import__("datetime").datetime.fromtimestamp(item.modified).strftime("%Y-%m-%d %H:%M")
            self.table.setItem(row, 5, QTableWidgetItem(modified))
            self.table.setItem(row, 6, QTableWidgetItem(str(item.path)))

        self.processed_label.setText(f"Processed: {len(rows)}")
        self.successful_label.setText("Successful: 0")
        self.failed_label.setText("Failed: 0")
        self.recovered_label.setText("Recycle Bin size: 0 B")

    def _apply_filters(self) -> None:
        search = self.search.text().strip().lower()
        category = self.category_filter.currentText()
        for row in range(self.table.rowCount()):
            name = self.table.item(row, 1).text().lower()
            path = self.table.item(row, 6).text().lower()
            row_category = self.table.item(row, 2).text()
            visible = (not search or search in name or search in path) and (category == "All" or row_category == category)
            self.table.setRowHidden(row, not visible)

    def _select_duplicates(self) -> None:
        for row in range(self.table.rowCount()):
            if self.table.item(row, 2).text() == "Duplicate":
                checkbox = self.table.cellWidget(row, 0)
                if isinstance(checkbox, QCheckBox):
                    checkbox.setChecked(True)

    def _select_all(self) -> None:
        for row in range(self.table.rowCount()):
            if not self.table.isRowHidden(row):
                checkbox = self.table.cellWidget(row, 0)
                if isinstance(checkbox, QCheckBox):
                    checkbox.setChecked(True)

    def _clear_selection(self) -> None:
        for row in range(self.table.rowCount()):
            checkbox = self.table.cellWidget(row, 0)
            if isinstance(checkbox, QCheckBox):
                checkbox.setChecked(False)

    def _export_csv(self) -> None:
        if self._scan_report is None:
            QMessageBox.warning(self, "No Scan Results", "Run a scan before exporting results.")
            return
        file_name, _ = QFileDialog.getSaveFileName(self, "Export Cleaning Results", "", "CSV files (*.csv)")
        if not file_name:
            return
        try:
            output = self.service.export_csv(self._scan_report, file_name)
            QMessageBox.information(self, "Export Complete", f"Results exported successfully:\n{output}")
        except Exception as exc:
            QMessageBox.critical(self, "Export Failed", str(exc))

    @staticmethod
    def _format_size(size: int) -> str:
        if size < 1024:
            return f"{size} B"
        if size < 1024 * 1024:
            return f"{size / 1024:.1f} KB"
        if size < 1024 * 1024 * 1024:
            return f"{size / 1024 / 1024:.1f} MB"
        return f"{size / 1024 / 1024 / 1024:.1f} GB"

    def closeEvent(self, event) -> None:
        if self._worker:
            self._worker.cancel()
        if self._thread:
            self._thread.quit()
            self._thread.wait(3000)
        super().closeEvent(event)
