from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.config.version import APP_DISPLAY_NAME


class HelpDocumentationPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QScrollArea.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("""
            QScrollArea {
                background: #1e1e1e;
                border: none;
            }
            QScrollBar:vertical {
                background: #1e1e1e;
                width: 10px;
                margin: 0;
            }
            QScrollBar::handle:vertical {
                background: #555b63;
                min-height: 28px;
                border-radius: 5px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0;
            }
        """)

        self.document = QWidget()
        self.document.setStyleSheet("background: #1e1e1e;")
        document_layout = QVBoxLayout(self.document)
        document_layout.setContentsMargins(24, 18, 24, 24)
        document_layout.setSpacing(18)

        document_layout.addWidget(self._about_page())
        document_layout.addWidget(self._module_guides_page())
        document_layout.addWidget(self._faq_page())
        document_layout.addWidget(self._contact_page())
        document_layout.addStretch()

        self.scroll_area.setWidget(self.document)
        layout.addWidget(self.scroll_area)

    def _content_page(self, title: str, body: str) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 4, 8, 8)
        layout.setSpacing(8)

        heading = QLabel(title)
        heading.setStyleSheet("font-size: 20px; font-weight: 600; color: #f1f3f5;")
        heading.setAlignment(Qt.AlignmentFlag.AlignLeft)

        content = QLabel()
        content.setTextFormat(Qt.TextFormat.RichText)
        content.setWordWrap(True)
        content.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        content.setStyleSheet("""
            QLabel {
                background: #25282c;
                color: #e4e7eb;
                border: 1px solid #444950;
                border-radius: 6px;
                padding: 14px;
                font-size: 14px;
            }
        """)
        content.setText(f"<div style='color:#e4e7eb'>{body}</div>")

        layout.addWidget(heading)
        layout.addWidget(content)
        return page

    def _about_page(self) -> QWidget:
        body = f"""
        <p><b>{APP_DISPLAY_NAME}</b></p>
        <p>File Master Pro brings several useful file-management tools together in one desktop application.</p>
        <p>It can create and extract archives, organize directories, convert files, extract text, clean unnecessary files, create QR codes, manage PDFs, and process images. Each tool works independently, so you can choose only the task you need.</p>
        """
        return self._content_page("About File Master Pro", body)

    def _module_guides_page(self) -> QWidget:
        body = """
        <h2>ZIP Tools</h2>
        <p><b>Purpose:</b> Create ZIP archives or extract existing ZIP files.</p>
        <p><b>Access:</b> Open the <b>ZIP Tools</b> tab.</p>
        <ol>
          <li>For a new archive, use <b>Add Files</b> or <b>Add Folder</b>.</li>
          <li>Choose an output folder and archive name, select a compression level, and optionally enable password protection.</li>
          <li>Select <b>Create ZIP</b>. For extraction, choose an archive and destination, enter a password if required, then select <b>Extract ZIP</b>.</li>
        </ol>
        <p>Created archives are saved in the folder you choose. Extracted files are placed in the destination folder you select. AES passwords are optional and are used only for ZIP creation and extraction that support password protection.</p>

        <h2>File Sorter</h2>
        <p><b>Purpose:</b> Organize files from a directory by file type or extension, modification date, or first letter.</p>
        <ol>
          <li>Open <b>File Sorter</b> and select the folder to organize.</li>
          <li>Choose a sorting method and whether separate category folders are needed.</li>
          <li>Leave <b>Move files instead of copying</b> unchecked to create an organized copy and choose a copy destination. Check it to organize the selected source folder directly.</li>
          <li>Select <b>Scan Directory</b>, then <b>Start Sorting</b>.</li>
        </ol>
        <p>Copy mode leaves the source folder unchanged. Move mode changes the source folder, and duplicate names receive automatic numbered suffixes.</p>

        <h2>File Converter</h2>
        <p><b>Purpose:</b> Convert supported documents, images, PDF pages, and media files.</p>
        <ol>
          <li>Open <b>File Converter</b> and select one input file.</li>
          <li>Choose a compatible output format.</li>
          <li>Select <b>Choose Save File</b>, enter or confirm the output name, and select <b>Convert File</b>.</li>
        </ol>
        <p>LibreOffice is required for supported document conversion. FFmpeg is required for audio and video conversion. Pillow, PyMuPDF, and the built-in document libraries handle supported image, PDF, text, DOCX, HTML, and PDF workflows. The output is written only to the Save File location you choose.</p>

        <h2>OCR</h2>
        <p><b>Purpose:</b> Extract text from images or PDF files.</p>
        <ol>
          <li>Open <b>OCR</b> and select a PNG, JPG, JPEG, BMP, TIFF, WebP, or PDF file.</li>
          <li>Choose a language or enable automatic language detection.</li>
          <li>Optionally enable image preprocessing.</li>
          <li>Select <b>Choose Save File</b>, choose TXT, PDF, or DOCX output, then select <b>Extract Text</b>.</li>
        </ol>
        <p>Tesseract OCR must be available on the computer. English, Spanish, French, German, and Japanese language data are supported where installed. Extracted text is shown for review and saved to the location you select.</p>

        <h2>File Cleaner</h2>
        <p><b>Purpose:</b> Find and review temporary files, duplicates, old or large files, and empty directories.</p>
        <ol>
          <li>Open <b>File Cleaner</b> and select the folder to scan.</li>
          <li>Enable one or more scan criteria and optionally enter custom temporary-file patterns.</li>
          <li>Select <b>Scan Directory</b>, review the results, and use search or category filters if needed.</li>
          <li>Choose files or folders to clean, then select <b>Clean Selected</b>.</li>
        </ol>
        <p>Direct cleaning sends selected files and supported directories to the Windows Recycle Bin. The separate retained-files option copies unselected files to a chosen folder and leaves the source folder unchanged. CSV results can be exported for review.</p>

        <h2>QR Code Generator</h2>
        <p><b>Purpose:</b> Generate a scannable QR code for an HTTP or HTTPS URL.</p>
        <ol>
          <li>Open <b>QR Code Generator</b> and enter a complete web address beginning with <code>http://</code> or <code>https://</code>.</li>
          <li>Choose a preset or custom canvas size, module style, error correction, and quiet-zone size.</li>
          <li>Optionally add a small centre logo.</li>
          <li>Select <b>Generate Preview</b>, then <b>Save PNG</b> to choose the PNG output location.</li>
        </ol>

        <h2>PDF Toolkit</h2>
        <p><b>Purpose:</b> Merge, split, rotate, extract, reorder, compress, or enlarge PDF files.</p>
        <ol>
          <li>Open <b>PDF Toolkit</b> and select the operation tab.</li>
          <li>For Merge, add at least two PDFs and arrange the order. For page operations, select a PDF and enter or select the required pages.</li>
          <li>Choose an output PDF or, for Split, an output folder.</li>
          <li>Select the operation button and review the completion message.</li>
        </ol>
        <p>Page ranges are based on existing PDF pages. Password-protected PDFs need the password entered in the shared password field. Compression may be lossless or use raster output if needed; raster compression can reduce selectable text or links. Enlargement adds valid padding and does not improve document quality.</p>

        <h2>Image Toolkit</h2>
        <p><b>Purpose:</b> Resize, crop, compress, enlarge, convert, rotate, or flip batches of images.</p>
        <ol>
          <li>Open <b>Image Toolkit</b> and add PNG, JPG, JPEG, or WebP images.</li>
          <li>Choose an operation and set its dimensions, crop area, target size, format, quality, rotation, or flip options.</li>
          <li>Select an output folder and, for Crop, review the interactive preview.</li>
          <li>Select <b>Process Batch</b>.</li>
        </ol>
        <p>Source images remain unchanged. Generated files are saved in the chosen output folder. Existing names are protected with automatic unique suffixes. Transparent images converted to JPEG use the selected JPEG background color.</p>
        """
        return self._content_page("Module Guides", body)

    def _faq_page(self) -> QWidget:
        body = """
        <h3>Where are output files saved?</h3>
        <p>Most modules ask you to choose an output folder or Save File location. The destination is displayed in the module before processing.</p>

        <h3>Can I choose a custom output directory?</h3>
        <p>Yes. ZIP Tools, File Sorter, Split PDF, and Image Toolkit provide folder selections. File Converter, OCR, QR Code Generator, and PDF operations provide Save File dialogs for the resulting file.</p>

        <h3>Can I cancel an operation?</h3>
        <p>Where the operation provides a <b>Cancel</b> button, you can stop processing while it is running. Completed files or currently running steps may be handled according to the module's cleanup and safety checks.</p>

        <h3>What happens if an operation fails?</h3>
        <p>The application displays an error or completion report when a file, destination, format, password, or required external tool prevents the operation. Selected source files are not automatically replaced unless the operation specifically reaches an approved output step.</p>

        <h3>What formats are supported?</h3>
        <p>Supported formats vary by module. Use the file-selection dialog and module guide in this section to confirm the formats shown for the operation you need.</p>

        <h3>Does File Master Pro need an internet connection?</h3>
        <p>No. The application does not need an internet connection for the included file-processing operations. QR codes are generated locally from the URL you enter.</p>

        <h3>What should I do after an error?</h3>
        <p>Read the message shown by the application. Check that the input exists, the destination is accessible, the selected format is compatible, and any required password or external program is available. Then retry the operation.</p>

        <h3>What happens if an operation is interrupted?</h3>
        <p>Most operations use temporary files or staged output and should leave original files unchanged. If an interruption occurs before output is finalized, review the destination and process the source again.</p>

        <h3>Does File Cleaner permanently delete files?</h3>
        <p>Direct cleaning moves selected files and supported empty directories to the Windows Recycle Bin. The separate retained-files mode does not clean the source folder; it creates a copy of the files you did not select.</p>
        """
        return self._content_page("Frequently Asked Questions", body)

    def _contact_page(self) -> QWidget:
        body = """
        <p>If you encounter a bug, experience unexpected behaviour, have a suggestion for improving File Master Pro, or have a question that is not answered in this documentation, you are welcome to contact the developer.</p>
        """
        return self._content_page("Contact the Developer", body)
