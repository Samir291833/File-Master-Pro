from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QThread, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.modules.pdf_toolkit.services.pdf_service import PDFService


class PDFWorker(QObject):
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


class PDFToolkitPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.service = PDFService()
        self._thread: QThread | None = None
        self._worker: PDFWorker | None = None
        self._busy = False
        self._operation_kind = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(9)

        password_row = QHBoxLayout()
        password_row.addWidget(QLabel("PDF password (if needed):"))
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Used to open protected source PDFs")
        password_row.addWidget(self.password, 1)
        layout.addLayout(password_row)

        self.operations = QTabWidget()
        self.operations.addTab(self._build_merge_tab(), "Merge")
        self.operations.addTab(self._build_split_tab(), "Split")
        self.operations.addTab(self._build_rotate_tab(), "Rotate")
        self.operations.addTab(self._build_extract_tab(), "Extract Pages")
        self.operations.addTab(self._build_reorder_tab(), "Reorder")
        self.operations.addTab(self._build_compress_tab(), "Compress")
        self.operations.addTab(self._build_enlarge_tab(), "Enlarge")
        layout.addWidget(self.operations, 1)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        layout.addWidget(self.progress)
        self.status = QLabel("Ready")
        layout.addWidget(self.status)
        self._ensure_worker()

    def _build_merge_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Add PDFs, then drag rows to set merge order."))
        self.merge_list = QListWidget()
        self.merge_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        layout.addWidget(self.merge_list, 1)
        buttons = QHBoxLayout()
        add_files = QPushButton("Add PDFs")
        add_files.clicked.connect(self._add_merge_files)
        remove = QPushButton("Remove Selected")
        remove.clicked.connect(self._remove_merge_files)
        clear = QPushButton("Clear All")
        clear.clicked.connect(self.merge_list.clear)
        for button in (add_files, remove, clear):
            buttons.addWidget(button)
        buttons.addStretch()
        layout.addLayout(buttons)
        self.merge_output = QLineEdit()
        save = QPushButton("Choose Save File")
        save.clicked.connect(lambda: self._choose_output(self.merge_output, "Merged PDF", "merged.pdf"))
        layout.addLayout(self._field_row("Output PDF:", self.merge_output, save))
        run = QPushButton("Merge PDFs")
        run.clicked.connect(self._start_merge)
        layout.addWidget(run)
        return page

    def _build_split_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.split_source = self._source_field(layout, "Input PDF:")
        self.split_page_count = QLabel("Page count: not loaded")
        layout.addWidget(self.split_page_count)
        self.split_ranges = QLineEdit()
        self.split_ranges.setPlaceholderText("Example: 1-5, 10-15")
        layout.addLayout(self._field_row("Page ranges:", self.split_ranges))
        layout.addWidget(QLabel("Ranges are 1-based. Pages beyond the file are clipped; unassigned pages go to a remaining-pages PDF."))
        self.split_directory = QLineEdit()
        browse = QPushButton("Choose Folder")
        browse.clicked.connect(self._choose_split_directory)
        layout.addLayout(self._field_row("Output folder:", self.split_directory, browse))
        run = QPushButton("Split PDF")
        run.clicked.connect(self._start_split)
        layout.addWidget(run)
        layout.addStretch()
        return page

    def _build_rotate_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.rotate_source = self._source_field(layout, "Input PDF:")
        self.rotate_pages = QLineEdit()
        self.rotate_pages.setPlaceholderText("Example: 1, 3-5")
        layout.addLayout(self._field_row("Pages:", self.rotate_pages))
        self.rotate_degrees = QComboBox()
        self.rotate_degrees.addItems(["90", "180", "270"])
        layout.addLayout(self._field_row("Rotation:", self.rotate_degrees))
        self.rotate_output = QLineEdit()
        save = QPushButton("Choose Save File")
        save.clicked.connect(lambda: self._choose_output(self.rotate_output, "Rotated PDF", "rotated.pdf"))
        layout.addLayout(self._field_row("Output PDF:", self.rotate_output, save))
        run = QPushButton("Rotate Selected Pages")
        run.clicked.connect(self._start_rotate)
        layout.addWidget(run)
        layout.addStretch()
        return page

    def _build_extract_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.extract_source = self._source_field(layout, "Input PDF:")
        self.extract_pages = QLineEdit()
        self.extract_pages.setPlaceholderText("Example: 1, 3-5")
        layout.addLayout(self._field_row("Pages to extract:", self.extract_pages))
        layout.addWidget(QLabel("Selected pages are written in their original document order."))
        self.extract_output = QLineEdit()
        save = QPushButton("Choose Save File")
        save.clicked.connect(lambda: self._choose_output(self.extract_output, "Extracted PDF", "extracted.pdf"))
        layout.addLayout(self._field_row("Output PDF:", self.extract_output, save))
        run = QPushButton("Extract Pages")
        run.clicked.connect(self._start_extract)
        layout.addWidget(run)
        layout.addStretch()
        return page

    def _build_reorder_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.reorder_source = self._source_field(layout, "Input PDF:")
        load = QPushButton("Load Page Thumbnails")
        load.clicked.connect(self._load_thumbnails)
        layout.addWidget(load)
        self.page_thumbnails = QListWidget()
        self.page_thumbnails.setViewMode(QListWidget.ViewMode.IconMode)
        self.page_thumbnails.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.page_thumbnails.setMovement(QListWidget.Movement.Snap)
        self.page_thumbnails.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.page_thumbnails.setIconSize(QSize(120, 160))
        self.page_thumbnails.setMinimumHeight(260)
        layout.addWidget(self.page_thumbnails, 1)
        self.reorder_output = QLineEdit()
        save = QPushButton("Choose Save File")
        save.clicked.connect(lambda: self._choose_output(self.reorder_output, "Reordered PDF", "reordered.pdf"))
        layout.addLayout(self._field_row("Output PDF:", self.reorder_output, save))
        run = QPushButton("Save New Page Order")
        run.clicked.connect(self._start_reorder)
        layout.addWidget(run)
        return page

    def _build_compress_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.compress_source = self._source_field(layout, "Input PDF:")
        self.compress_target = QDoubleSpinBox()
        self.compress_target.setRange(0.01, 4096)
        self.compress_target.setDecimals(2)
        self.compress_target.setValue(2.0)
        self.compress_target.setSuffix(" MB")
        layout.addLayout(self._field_row("Target size:", self.compress_target))
        self.compress_quality = QComboBox()
        self.compress_quality.addItems(["Lossless", "Balanced", "Smallest"])
        layout.addLayout(self._field_row("Method:", self.compress_quality))
        note = QLabel("Balanced and Smallest may rasterize pages if lossless optimization cannot reach the target. Rasterized text may no longer be selectable/searchable.")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.compress_output = QLineEdit()
        save = QPushButton("Choose Save File")
        save.clicked.connect(lambda: self._choose_output(self.compress_output, "Compressed PDF", "compressed.pdf"))
        layout.addLayout(self._field_row("Output PDF:", self.compress_output, save))
        run = QPushButton("Compress PDF")
        run.clicked.connect(self._start_compress)
        layout.addWidget(run)
        layout.addStretch()
        return page

    def _build_enlarge_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.enlarge_source = self._source_field(layout, "Input PDF:")
        self.enlarge_target = QDoubleSpinBox()
        self.enlarge_target.setRange(0.01, 4096)
        self.enlarge_target.setDecimals(2)
        self.enlarge_target.setValue(2.0)
        self.enlarge_target.setSuffix(" MB")
        layout.addLayout(self._field_row("Target size:", self.enlarge_target))
        layout.addWidget(QLabel("This appends valid trailing whitespace. PDF content, visual quality, and resolution do not improve."))
        self.enlarge_output = QLineEdit()
        save = QPushButton("Choose Save File")
        save.clicked.connect(lambda: self._choose_output(self.enlarge_output, "Enlarged PDF", "enlarged.pdf"))
        layout.addLayout(self._field_row("Output PDF:", self.enlarge_output, save))
        run = QPushButton("Enlarge PDF File")
        run.clicked.connect(self._start_enlarge)
        layout.addWidget(run)
        layout.addStretch()
        return page

    @staticmethod
    def _field_row(label: str, field: QWidget, button: QPushButton | None = None) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addWidget(QLabel(label))
        row.addWidget(field, 1)
        if button:
            row.addWidget(button)
        return row

    def _source_field(self, layout: QVBoxLayout, label: str) -> QLineEdit:
        field = QLineEdit()
        field.setReadOnly(True)
        browse = QPushButton("Select PDF")
        browse.clicked.connect(lambda _checked=False, target=field: self._choose_source(target))
        layout.addLayout(self._field_row(label, field, browse))
        return field

    def _choose_source(self, field: QLineEdit) -> None:
        source, _ = QFileDialog.getOpenFileName(self, "Select PDF", "", "PDF files (*.pdf)")
        if not source:
            return
        field.setText(source)
        if field is getattr(self, "split_source", None):
            self._refresh_page_count(source)
        self._suggest_output_for_source(source)

    def _refresh_page_count(self, source: str) -> None:
        try:
            info = self.service.inspect(source, self.password.text() or None)
            self.split_page_count.setText(f"Page count: {info.page_count}")
            if info.encrypted:
                self.split_page_count.setText(f"Page count: {info.page_count} (protected PDF opened)")
        except Exception as exc:
            self.split_page_count.setText(f"Page count unavailable: {exc}")

    def _suggest_output_for_source(self, source: str) -> None:
        mapping = (
            ("rotate_source", "rotate_output", "_rotated"),
            ("extract_source", "extract_output", "_pages"),
            ("reorder_source", "reorder_output", "_reordered"),
            ("compress_source", "compress_output", "_compressed"),
            ("enlarge_source", "enlarge_output", "_enlarged"),
        )
        for source_attr, output_attr, suffix in mapping:
            if getattr(self, source_attr, None) is not None and getattr(self, source_attr).text() == source:
                getattr(self, output_attr).setText(str(Path(source).with_name(Path(source).stem + suffix + ".pdf")))

    def _add_merge_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Select PDFs to Merge", "", "PDF files (*.pdf)")
        existing = {self.merge_list.item(index).data(Qt.ItemDataRole.UserRole) for index in range(self.merge_list.count())}
        for file_name in files:
            resolved = str(Path(file_name).resolve())
            if resolved not in existing:
                item = QListWidgetItem(Path(resolved).name)
                item.setToolTip(resolved)
                item.setData(Qt.ItemDataRole.UserRole, resolved)
                self.merge_list.addItem(item)
                existing.add(resolved)
        if self.merge_list.count() and not self.merge_output.text():
            first = Path(self.merge_list.item(0).data(Qt.ItemDataRole.UserRole))
            self.merge_output.setText(str(first.with_name(first.stem + "_merged.pdf")))

    def _remove_merge_files(self) -> None:
        for item in self.merge_list.selectedItems():
            self.merge_list.takeItem(self.merge_list.row(item))

    def _choose_split_directory(self) -> None:
        directory = QFileDialog.getExistingDirectory(self, "Choose Split Output Folder")
        if directory:
            self.split_directory.setText(directory)

    def _choose_output(self, field: QLineEdit, title: str, default_name: str) -> None:
        source = self._active_source_for_output(field)
        suggested = str(Path(source).with_name(Path(source).stem + "_" + default_name)) if source else default_name
        output, _ = QFileDialog.getSaveFileName(self, title, suggested, "PDF files (*.pdf)")
        if output:
            path = Path(output)
            if path.suffix.lower() != ".pdf":
                path = path.with_suffix(".pdf")
            field.setText(str(path))

    def _active_source_for_output(self, output: QLineEdit) -> str:
        pairs = (
            ("rotate_output", "rotate_source"),
            ("extract_output", "extract_source"),
            ("reorder_output", "reorder_source"),
            ("compress_output", "compress_source"),
            ("enlarge_output", "enlarge_source"),
        )
        for output_attr, source_attr in pairs:
            if getattr(self, output_attr, None) is output:
                return getattr(self, source_attr).text()
        return ""

    def _confirm_overwrite(self, output: str) -> bool:
        if not Path(output).exists():
            return False
        answer = QMessageBox.question(
            self,
            "Overwrite PDF",
            f"The output already exists:\n{output}\n\nReplace it after the new PDF is written successfully?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _start_merge(self) -> None:
        paths = [self.merge_list.item(index).data(Qt.ItemDataRole.UserRole) for index in range(self.merge_list.count())]
        if len(paths) < 2:
            QMessageBox.warning(self, "Select PDFs", "Add at least two PDFs to merge.")
            return
        output = self.merge_output.text().strip()
        if not output:
            QMessageBox.warning(self, "Choose Output", "Choose an output PDF path.")
            return
        overwrite = self._confirm_overwrite(output)
        if Path(output).exists() and not overwrite:
            return
        password = self.password.text() or None
        self._start_operation("merge", lambda progress, cancelled: self.service.merge(paths, output, password, progress, cancelled, overwrite))

    def _start_split(self) -> None:
        source = self.split_source.text().strip()
        ranges = self.split_ranges.text().strip()
        directory = self.split_directory.text().strip()
        if not source or not ranges or not directory:
            QMessageBox.warning(self, "Missing Details", "Select a PDF, enter page ranges, and choose an output folder.")
            return
        self._start_operation("split", lambda progress, cancelled: self.service.split(source, ranges, directory, self.password.text() or None, progress, cancelled))

    def _start_rotate(self) -> None:
        source, pages, output = self.rotate_source.text().strip(), self.rotate_pages.text().strip(), self.rotate_output.text().strip()
        if not source or not pages or not output:
            QMessageBox.warning(self, "Missing Details", "Select a PDF, enter pages, and choose an output path.")
            return
        overwrite = self._confirm_overwrite(output)
        if Path(output).exists() and not overwrite:
            return
        self._start_operation("single", lambda progress, cancelled: self.service.rotate(source, pages, int(self.rotate_degrees.currentText()), output, self.password.text() or None, progress, cancelled, overwrite))

    def _start_extract(self) -> None:
        source, pages, output = self.extract_source.text().strip(), self.extract_pages.text().strip(), self.extract_output.text().strip()
        if not source or not pages or not output:
            QMessageBox.warning(self, "Missing Details", "Select a PDF, enter pages, and choose an output path.")
            return
        overwrite = self._confirm_overwrite(output)
        if Path(output).exists() and not overwrite:
            return
        self._start_operation("single", lambda progress, cancelled: self.service.extract_pages(source, pages, output, self.password.text() or None, progress, cancelled, overwrite))

    def _load_thumbnails(self) -> None:
        source = self.reorder_source.text().strip()
        if not source:
            QMessageBox.warning(self, "Select PDF", "Select a PDF to load page thumbnails.")
            return
        password = self.password.text() or None
        self._start_operation("thumbnails", lambda progress, cancelled: self.service.render_thumbnails(source, password, 180, progress, cancelled))

    def _start_reorder(self) -> None:
        source = self.reorder_source.text().strip()
        output = self.reorder_output.text().strip()
        if not source or not output or self.page_thumbnails.count() == 0:
            QMessageBox.warning(self, "Missing Details", "Load page thumbnails and choose an output path.")
            return
        page_order = [self.page_thumbnails.item(index).data(Qt.ItemDataRole.UserRole) for index in range(self.page_thumbnails.count())]
        overwrite = self._confirm_overwrite(output)
        if Path(output).exists() and not overwrite:
            return
        self._start_operation("single", lambda progress, cancelled: self.service.reorder_pages(source, page_order, output, self.password.text() or None, progress, cancelled, overwrite))

    def _start_compress(self) -> None:
        source, output = self.compress_source.text().strip(), self.compress_output.text().strip()
        if not source or not output:
            QMessageBox.warning(self, "Missing Details", "Select a PDF and choose an output path.")
            return
        quality = self.compress_quality.currentText()
        if quality != "Lossless":
            answer = QMessageBox.warning(
                self,
                "Possible Rasterization",
                "If lossless optimization cannot reach the target, pages may be rasterized and text may no longer be selectable. Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        overwrite = self._confirm_overwrite(output)
        if Path(output).exists() and not overwrite:
            return
        target = self.compress_target.value()
        self._start_operation("single", lambda progress, cancelled: self.service.compress(source, output, target, quality, self.password.text() or None, progress, cancelled, overwrite))

    def _start_enlarge(self) -> None:
        source, output = self.enlarge_source.text().strip(), self.enlarge_output.text().strip()
        if not source or not output:
            QMessageBox.warning(self, "Missing Details", "Select a PDF and choose an output path.")
            return
        overwrite = self._confirm_overwrite(output)
        if Path(output).exists() and not overwrite:
            return
        self._start_operation("single", lambda progress, cancelled: self.service.enlarge(source, output, self.enlarge_target.value(), self.password.text() or None, progress, cancelled, overwrite))

    def _start_operation(self, kind: str, operation) -> None:
        if self._busy:
            return
        self._operation_kind = kind
        self._busy = True
        self.progress.setValue(0)
        self.status.setText("Processing")
        if self._thread is None or self._worker is None:
            self._ensure_worker()
        self._worker.set_operation(operation)
        self._thread.start()

    def _ensure_worker(self) -> None:
        if self._thread is not None:
            return
        self._thread = QThread(self)
        self._worker = PDFWorker()
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._operation_finished)
        self._worker.failed.connect(self._operation_failed)

    def _on_progress(self, value: int, message: str) -> None:
        self.progress.setValue(value)
        self.status.setText(message)

    def _cancel_operation(self) -> None:
        if self._worker:
            self._worker.cancel()

    def _operation_finished(self, result: object) -> None:
        self._busy = False
        if self._thread:
            self._thread.quit()
        if self._operation_kind == "thumbnails":
            self._show_thumbnails(result)
            self.status.setText(f"Loaded {len(result)} page thumbnails. Drag pages to reorder.")
            return
        self.progress.setValue(100)
        if isinstance(result, list):
            paths = [str(item.output_path) for item in result]
            self.status.setText(f"Split completed: {len(paths)} PDF file(s)")
            QMessageBox.information(self, "PDF Split Complete", "Created:\n" + "\n".join(paths))
        else:
            self.status.setText(f"Completed: {result.output_path} ({self._format_size(result.output_size)})")
            detail = result.message or f"Output size: {self._format_size(result.output_size)}"
            if result.target_met is False:
                QMessageBox.warning(self, "PDF Operation Complete", detail)
            else:
                QMessageBox.information(self, "PDF Operation Complete", detail)

    def _show_thumbnails(self, thumbnails) -> None:
        self.page_thumbnails.clear()
        for page_number, image_data, width, height, rotation in thumbnails:
            pixmap = QPixmap()
            pixmap.loadFromData(image_data, "PNG")
            item = QListWidgetItem(
                QIcon(pixmap),
                f"Page {page_number}\n{width:.0f} × {height:.0f} pt\nRotation {rotation}°",
            )
            item.setData(Qt.ItemDataRole.UserRole, page_number)
            self.page_thumbnails.addItem(item)

    def _operation_failed(self, message: str) -> None:
        self._busy = False
        if self._thread:
            self._thread.quit()
        self.status.setText("Failed: " + message)
        QMessageBox.critical(self, "PDF Operation Failed", message)

    def _format_size(self, size: int) -> str:
        return f"{size / (1024 * 1024):.2f} MB"

    def closeEvent(self, event) -> None:
        if self._worker:
            self._worker.cancel()
        if self._thread:
            self._thread.quit()
            self._thread.wait(3000)
        super().closeEvent(event)
