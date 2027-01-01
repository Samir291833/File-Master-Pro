# File Master Pro v1.0 (MUFIM)

**Multi Utility File Interface Manager**

File Master Pro is a Python-based desktop application designed to bring multiple everyday file-management and file-processing utilities together in one unified interface.

The goal is to provide users with a single, convenient application for managing, organizing, converting, and processing different types of files without relying on multiple separate utilities.

## Implemented Features

### ZIP Tools

ZIP Tools is implemented and provides:

- ZIP Maker for individual files and folders.
- Multiple file and folder selections with individual removal and clear-all controls.
- Low, Medium, and High compression levels.
- Optional AES password protection.
- Output folder and archive filename selection.
- Overwrite confirmation before replacing an existing archive.
- ZIP Extractor with archive and destination selection.
- Automatic extraction destination naming based on the archive filename.
- Password-protected archive extraction.
- Progress reporting, cancellation, and user-readable error messages.
- ZIP Slip protection, destination containment checks, duplicate-entry rejection, and staging cleanup.

### File Sorter

File Sorter is implemented and provides:

- Selection of a source directory.
- Sorting by file type or extension, date modified, or first letter of filename.
- Optional category folders for each sorting category.
- Copy mode that preserves the original directory and creates an organized copy.
- Move mode that organizes files inside the original directory.
- Destination selection for copy-mode output.
- Duplicate filename protection with automatic suffixes.
- Progress, cancellation, completion reports, and error reporting.

In copy mode with category folders enabled, only category folders and their files appear in the organized copy; original root-file duplicates are not retained there.

### QR Code Generator

QR Code Generator is implemented and provides:

- HTTP and HTTPS URL validation.
- 720 × 720, 1280 × 1280, and 1920 × 1920 presets plus custom canvas dimensions.
- Square and rounded QR modules.
- Optional centre logo with a conservative size limit and automatic High error correction.
- Selectable error-correction levels and quiet-zone size.
- Preview and native PNG save dialog with overwrite confirmation.
- White padding for custom rectangular canvases; QR modules remain square and are never stretched.
- Validation and scannability tests for generated images.

### File Converter

File Converter is implemented and provides:

- A single-file input workflow with detected-format display.
- Format-specific output options.
- Native Save File dialogs and overwrite confirmation.
- Document conversion through LibreOffice.
- Text, HTML, DOCX, PDF, ODT, RTF, and PDF text workflows.
- Image conversion through Pillow.
- PDF page rendering to PNG or JPG through PyMuPDF.
- Audio and video conversion through FFmpeg.
- MKV, MP4, AVI, MOV, WEBM, MPG, GIF, MP3, and WAV media workflows where supported.
- Background processing, cancellation, progress, completion popups, and automatic reset.
- Clear errors for missing FFmpeg, missing LibreOffice, unsupported combinations, corrupt files, and failed output writes.

The installed external-tool requirement is Windows-native FFmpeg and LibreOffice. The implementation also uses Pillow, PyMuPDF, pypdf, python-docx, reportlab, and Beautiful Soup as Python libraries.

### OCR

OCR is implemented and provides:

- Image OCR for PNG, JPG, JPEG, BMP, TIFF, and WebP files.
- Multipage PDF OCR.
- English, Spanish, French, German, and Japanese language selection.
- Optional automatic language heuristics.
- Optional image preprocessing for improved recognition.
- Extracted-text preview before saving.
- TXT, PDF, and DOCX output formats.
- Progress, cancellation, completion notifications, and readable errors.

### File Cleaner

File Cleaner is implemented and provides:

- Directory selection and non-destructive scanning.
- Temporary-file, duplicate-file, age, size, and empty-directory criteria.
- SHA-256 exact duplicate identification.
- Custom temporary-file patterns in addition to built-in patterns.
- A selectable results table with full path, type, size, category, and modified date.
- Search and category filtering.
- Select All, Clear Selection, and Select Duplicates actions.
- Direct cleaning through the Windows Recycle Bin.
- Separate retained-files folders that preserve directory structure.
- CSV export for reviewable scan results.
- Background processing, cancellation, confirmation, and cleaning reports.

The separate-retained-folder mode leaves the source directory untouched. Direct cleaning moves confirmed selected files to the Windows Recycle Bin, allowing recovery through Windows rather than application-level rollback.

### PDF Toolkit

PDF Toolkit is implemented and provides:

- Merge multiple PDFs in a user-defined drag-and-drop order.
- Split PDFs into multiple page ranges, clip ranges to existing pages, and collect unassigned pages separately.
- Rotate selected pages by 90°, 180°, or 270°.
- Extract selected pages in original document order.
- Reorder pages using draggable visual thumbnails with page dimensions and rotation details.
- Lossless PDF optimization and optional raster-based size reduction with a target-size report.
- Increase file size to a requested target by appending valid trailing whitespace without changing PDF content.
- Open password-protected PDFs with a supplied password.
- Preserve source files, report output sizes, and warn when raster compression may affect selectable content.

### Image Toolkit

Image Toolkit is implemented and provides:

- Batch selection of PNG, JPG, JPEG, and WebP images.
- Resize with exact or aspect-preserving dimensions.
- Interactive preview cropping with freeform and fixed-aspect selections.
- Target-size compression with iterative quality reduction and target attainment reporting.
- Target-size enlargement for PNG and JPEG while preserving the original decoded pixels.
- Convert, rotate, and horizontal or vertical flip operations.
- EXIF orientation normalization and optional metadata or color-profile preservation.
- Collision-safe output names, staging, atomic replacement, and per-file success or failure reporting.
- Transparent-to-JPEG compositing with a configurable background color.

### Help & Documentation

Help & Documentation is implemented and provides:

- A concise File Master Pro v1.0 overview.
- Separate guides for every implemented module.
- Practical step-by-step instructions for each supported operation.
- Frequently Asked Questions with verified application behavior.
- A developer contact invitation without exposing personal contact details.

## Planned Modules

There are no planned utility modules remaining for v1.0.

## Technology Stack

- **Programming Language:** Python 3.15
- **Application Type:** Native Windows desktop application
- **GUI Framework:** PySide6 6.12.1
- **Password-Protected ZIP Library:** pyzipper 0.4.0
- **Document Processing:** LibreOffice, python-docx, reportlab, pypdf
- **Image and PDF Processing:** Pillow, PyMuPDF
- **HTML Processing:** Beautiful Soup
- **Media Processing:** FFmpeg
- **OCR Engine:** Tesseract OCR 5.4.0
- **OCR Preprocessing:** OpenCV Headless and NumPy
- **Safe Deletion:** Send2Trash 2.2.0
- **QR Generation:** qrcode 8.3.1 with Pillow support
- **PDF Optimization:** pikepdf 10.21.0
- **Automated Testing:** pytest 9.2.0
- **Target Platform:** Windows

## Requirements

### Python Environment

- Python 3.15 or newer.
- A Windows virtual environment in `Main/.venv`.
- Windows 10 or Windows 11.

### Python Packages

Python dependencies are listed in `requirements.txt` and divided by application area:

- Core application: PySide6 and pyzipper.
- File Converter: Pillow, PyMuPDF, pypdf, python-docx, reportlab, and Beautiful Soup.
- OCR: pytesseract, OpenCV Headless, and NumPy.
- File Cleaner: Send2Trash.
- QR Code Generator: qrcode with Pillow support.
- PDF Toolkit: pypdf, PyMuPDF, and pikepdf.
- Image Toolkit: shares Pillow with File Converter and QR Code Generator.
- Testing: pytest.

Install all Python packages from the `Main/` repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### External System Programs

LibreOffice, FFmpeg, and Tesseract OCR are external Windows programs. They are not Python packages and are not listed in `requirements.txt`.

#### LibreOffice

LibreOffice is required for document conversions involving DOC, DOCX, ODT, RTF, PDF, TXT, and HTML.

- Download: https://www.libreoffice.org/download/
- Default detected location:

```text
C:\Program Files\LibreOffice\program\soffice.exe
```

Document conversion is unavailable when LibreOffice cannot be found.

#### FFmpeg

FFmpeg is required for audio and video conversions, including MP3, WAV, FLAC, AAC, M4A, OGG, OPUS, MP4, MKV, AVI, MOV, WEBM, MPG, MPEG, and GIF operations.

Install it with Winget:

```powershell
winget install Gyan.FFmpeg
```

The application detects FFmpeg through `PATH` and the installed WinGet package location. Media conversion is unavailable when FFmpeg cannot be found.

#### Tesseract OCR

Tesseract OCR is required for image and PDF text extraction.

Install it with Winget:

```powershell
winget install UB-Mannheim.TesseractOCR
```

The application also expects trained language data for the selected OCR language. This project uses English, Spanish, French, German, and Japanese language data. OCR is unavailable when Tesseract or the required traineddata files cannot be found.

### Feature Availability

FFmpeg and LibreOffice are not required to start the application or use ZIP Tools and File Sorter. Tesseract OCR is needed only for OCR operations. Each external program is required only by its corresponding module or conversion family.

## Installation

From the `Main/` repository root:

1. Create or activate the existing `.venv` environment.
2. Install the Python requirements.
3. Install LibreOffice, FFmpeg, and/or Tesseract only if the related module features are needed.
4. Launch the application.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

## How to Run

From the repository root:

```powershell
.\.venv\Scripts\python.exe main.py
```

## How to Use File Sorter

1. Open the **File Sorter** tab.
2. Select the directory to organize.
3. Choose File type or extension, Date modified, or First letter of filename.
4. Enable category folders if files should be placed into category subfolders.
5. Leave **Move files instead of copying** unchecked to create an organized copy and select a destination.
6. Check **Move files instead of copying** to organize the source directory directly.
7. Select **Scan Directory** to review eligible files.
8. Select **Start Sorting**.

Copy mode leaves the source directory unchanged. Existing copy destinations require confirmation before replacement.

## How to Use File Converter

1. Open the **File Converter** tab.
2. Select one input file.
3. Review the detected format.
4. Choose one of the compatible output formats.
5. Choose the destination and filename with **Choose Save File**.
6. Select **Convert File**.
7. Review the completion or error message. Successful conversion automatically resets the page.

Conversion output is written to a separate file and never silently overwrites an existing output.

## How to Use OCR

1. Open the **OCR** tab.
2. Select one PNG, JPG, JPEG, BMP, TIFF, WebP, or PDF file.
3. Choose English, Spanish, French, German, or Japanese.
4. Optionally enable automatic language detection.
5. Optionally enable image preprocessing.
6. Choose TXT, PDF, or DOCX output.
7. Choose the Save File destination.
8. Select **Extract Text**.

For PDF input, all pages are processed in sequence. Extracted text appears in the preview and is saved only after a successful extraction.

## How to Use File Cleaner

1. Open the **File Cleaner** tab.
2. Select the directory to scan.
3. Enable temporary files, duplicates, old files, large files, and/or empty directories.
4. Add comma-separated custom temporary patterns if needed.
5. Select **Scan Directory** and review the results.
6. Search or filter results, deselect items that should be retained, or use the bulk selection actions.
7. Choose direct Recycle Bin cleaning or create a separate retained-files folder.
8. Select **Clean Selected** and confirm the operation.

Direct cleaning moves only selected files or empty directories to the Windows Recycle Bin. The separate-folder option copies every unselected file while preserving the original directory structure and leaves the source untouched.

## How to Use QR Code Generator

1. Open the **QR Code Generator** tab.
2. Enter a complete `http://` or `https://` URL.
3. Choose a preset or enter custom canvas dimensions.
4. Choose Square or Rounded modules.
5. Set error correction and quiet-zone size.
6. Optionally select a centre logo. A logo automatically enables High error correction and is constrained to preserve scannability.
7. Select **Generate Preview**.
8. Select **Save PNG** to choose the output path.

Custom non-square canvases center a square QR code on a white background; the code itself is not distorted.

## How to Use PDF Toolkit

Open the **PDF Toolkit** tab and choose one of the seven operation tabs:

- **Merge:** Add at least two PDFs, drag them into the desired sequence, choose an output, and merge.
- **Split:** Enter page ranges such as `1-5, 10-15`; ranges are 1-based, clipped at the actual page count, and remaining pages are saved separately when any remain.
- **Rotate:** Enter selected pages/ranges and choose 90°, 180°, or 270°.
- **Extract Pages:** Enter pages/ranges; the output follows their original document order.
- **Reorder:** Load thumbnails, drag pages into the new order, and save a new PDF.
- **Compress:** Set a target size and choose Lossless, Balanced, or Smallest. Raster fallback may make page text non-selectable; the resulting size and target status are reported.
- **Enlarge:** Set a target size. Trailing whitespace increases file size without improving or changing PDF content.

Enter the source password in the shared password field when working with protected documents. Originals remain unchanged, and existing outputs require overwrite confirmation.

## How to Use Image Toolkit

1. Open the **Image Toolkit** tab and add one or more PNG, JPG, JPEG, or WebP images.
2. Choose Resize, Crop, Compress, Enlarge, Convert, or Rotate / Flip.
3. Set the operation-specific dimensions, crop area, target size, output format, quality, or rotation options.
4. Select an output directory and review the preview for Crop operations.
5. Select **Process Batch** to run the batch in the background.

Original files remain unchanged. JPEG conversion composites transparent pixels over the configured background color. Resize and crop outputs use the existing file format unless another output format is selected. Per-file results report success, failure, output size, and target-size status.

## How to Use Help & Documentation

1. Open the **Help & Documentation** tab.
2. Scroll vertically through the complete documentation page.
3. Read the sections in this order:
   - About File Master Pro
   - Module Guides
   - Frequently Asked Questions
   - Contact the Developer
4. Use the module guides to confirm supported formats, required tools, output locations, and step-by-step workflows.

The Help & Documentation section explains end-user workflows and contains no developer configuration or technical architecture details.

## How to Use ZIP Tools

### Create an archive

1. Open the **ZIP Tools** tab.
2. Select the **ZIP Maker** section.
3. Add files and folders, then review or remove selections.
4. Choose an output folder and archive filename.
5. Select Low, Medium, or High compression.
6. Optionally enable password protection and confirm the password.
7. Select **Create ZIP**.

### Extract an archive

1. Open the **ZIP Tools** tab.
2. Select the **ZIP Extractor** section.
3. Choose a `.zip` archive and extraction destination.
4. Enter the password when the archive is protected.
5. Select **Extract ZIP**.

Existing output conflicts require explicit confirmation. Unsafe archive paths are rejected.

## Automated Tests

Run the complete test suite with:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The suite covers ZIP archives, File Sorter behavior, File Converter format detection and conversions, OCR input/output, File Cleaner criteria and cleanup modes, QR generation and scan decoding, PDF merging, splitting, page operations, thumbnails, password handling, compression, enlargement, output safety, Image Toolkit resize, crop, conversion, metadata, compression, enlargement, batch-result behavior, and Help & Documentation navigation and content.

## Project Structure

```text
Main/
│
├── main.py
├── README.md
├── LICENSE
├── requirements.txt
├── .gitignore
├── app/
│   ├── __init__.py
│   ├── main_window.py
│   ├── modules/
│   │   ├── zip_tools/
│   │   │   ├── ui/
│   │   │   └── services/
│   │   ├── file_sorter/
│   │   │   ├── ui/
│   │   │   └── services/
│   │   ├── file_converter/
│   │   │   ├── ui/
│   │   │   └── services/
│   │   ├── ocr/
│   │   │   ├── ui/
│   │   │   └── services/
│   │   ├── file_cleaner/
│   │   │   ├── ui/
│   │   │   └── services/
│   │   ├── qr_code_generator/
│   │   │   ├── ui/
│   │   │   └── services/
│   │   ├── pdf_toolkit/
│   │   │   ├── ui/
│   │   │   └── services/
│   │   ├── image_toolkit/
│   │   │   ├── ui/
│   │   │   └── services/
│   │   └── help_documentation/
│   │       └── ui/
│   └── config/
│       ├── __init__.py
│       └── version.py
└── tests/
    ├── modules/
        ├── zip_tools/
        ├── file_sorter/
        ├── file_converter/
        ├── ocr/
        ├── file_cleaner/
        ├── qr_code_generator/
        ├── pdf_toolkit/
        └── image_toolkit/
    └── test_help_documentation.py
```

## Development Status

**Current Stage:** File Master Pro v1.0

The application window, horizontal module navigation, all eight utility modules, Help & Documentation, centralized v1.0 version information, background processing, file safety checks, and automated module tests are implemented and verified.

All planned utility modules and the final Help & Documentation section are complete. The complete suite contains 122 passing tests, native startup and tab smoke checks have passed, and no application-wide General Settings section is included in v1.0.

## Project Closure

File Master Pro v1.0 is finalized. The ZIP, File Sorter, File Converter, OCR, File Cleaner, QR Code Generator, PDF Toolkit, Image Toolkit, and Help & Documentation modules have been implemented and verified. No planned modules remain for this version. Future changes should be recorded as post-v1.0 work only.
