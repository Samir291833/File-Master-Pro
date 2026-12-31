from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QMainWindow, QTabWidget

from app.modules.zip_tools.ui.zip_page import ZipPage
from app.modules.file_sorter.ui.file_sorter_page import FileSorterPage
from app.modules.file_converter.ui.file_converter_page import FileConverterPage
from app.modules.ocr.ui.ocr_page import OCRPage
from app.modules.file_cleaner.ui.file_cleaner_page import FileCleanerPage


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("File Master Pro")
        self.resize(980, 680)

        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.addTab(ZipPage(), "ZIP Tools")
        tabs.addTab(FileSorterPage(), "File Sorter")
        tabs.addTab(FileConverterPage(), "File Converter")
        tabs.addTab(OCRPage(), "OCR")
        tabs.addTab(FileCleanerPage(), "File Cleaner")

        for name in (
            "QR Code",
            "PDF Toolkit",
            "Image Toolkit",
            "Settings",
            "Help",
            "Documentation",
        ):
            placeholder = QLabel(f"{name} is not available in this version")
            placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
            tabs.addTab(placeholder, name)

        self.setCentralWidget(tabs)
