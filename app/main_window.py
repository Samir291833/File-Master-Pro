from PySide6.QtWidgets import QMainWindow, QTabWidget

from app.modules.zip_tools.ui.zip_page import ZipPage
from app.modules.file_sorter.ui.file_sorter_page import FileSorterPage
from app.modules.file_converter.ui.file_converter_page import FileConverterPage
from app.modules.ocr.ui.ocr_page import OCRPage
from app.modules.file_cleaner.ui.file_cleaner_page import FileCleanerPage
from app.modules.qr_code_generator.ui.qr_code_page import QRCodePage
from app.modules.pdf_toolkit.ui.pdf_toolkit_page import PDFToolkitPage
from app.modules.image_toolkit.ui.image_toolkit_page import ImageToolkitPage
from app.config.version import APP_DISPLAY_NAME
from app.modules.help_documentation.ui.help_documentation_page import HelpDocumentationPage


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_DISPLAY_NAME)
        self.resize(980, 680)

        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.addTab(ZipPage(), "ZIP Tools")
        tabs.addTab(FileSorterPage(), "File Sorter")
        tabs.addTab(FileConverterPage(), "File Converter")
        tabs.addTab(OCRPage(), "OCR")
        tabs.addTab(FileCleanerPage(), "File Cleaner")
        tabs.addTab(QRCodePage(), "QR Code Generator")
        tabs.addTab(PDFToolkitPage(), "PDF Toolkit")
        tabs.addTab(ImageToolkitPage(), "Image Toolkit")
        tabs.addTab(HelpDocumentationPage(), "Help & Documentation")

        self.setCentralWidget(tabs)
