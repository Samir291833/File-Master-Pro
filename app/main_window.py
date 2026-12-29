from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QMainWindow, QTabWidget

from app.modules.zip_tools.ui.zip_page import ZipPage


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("File Master Pro")
        self.resize(980, 680)

        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.addTab(ZipPage(), "ZIP Tools")

        for name in (
            "File Sorter",
            "File Converter",
            "OCR",
            "File Cleaner",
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
