# File Master Pro (MUFIM)

**Multi Utility File Interface Manager**

File Master Pro is a Python-based desktop application designed to bring multiple everyday file-management and file-processing utilities together in one unified interface.

The goal is to provide users with a single, convenient application for managing, organizing, converting, and processing different types of files without relying on multiple separate utilities.

## Implemented Features

### ZIP Tools

ZIP Tools is currently the functional module. It provides:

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

## Planned Modules

The following modules are represented in the application navigation but are not yet implemented:

- OCR
- File Cleaner
- QR Code Generator
- PDF Toolkit
- Image Toolkit
- General Settings
- Help
- Documentation

## Technology Stack

- **Programming Language:** Python 3.15
- **Application Type:** Native Windows desktop application
- **GUI Framework:** PySide6 6.12.1
- **Password-Protected ZIP Library:** pyzipper 0.4.0
- **Document Processing:** LibreOffice, python-docx, reportlab, pypdf
- **Image and PDF Processing:** Pillow, PyMuPDF
- **HTML Processing:** Beautiful Soup
- **Media Processing:** FFmpeg
- **Automated Testing:** pytest 9.2.0
- **Target Platform:** Windows

## Requirements

### Python Environment

- Python 3.15 or newer.
- A Windows virtual environment in `main/.venv`.
- Windows 10 or Windows 11.

### Python Packages

Python dependencies are listed in `requirements.txt` and divided by application area:

- Core application: PySide6 and pyzipper.
- File Converter: Pillow, PyMuPDF, pypdf, python-docx, reportlab, and Beautiful Soup.
- Testing: pytest.

Install all Python packages from the `main/` repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### External System Programs

LibreOffice and FFmpeg are external Windows programs. They are not Python packages and are not listed in `requirements.txt`.

#### LibreOffice

LibreOffice is required for document conversions involving DOC, DOCX, ODT, RTF, PDF, TXT, and HTML.

- Download: https://www.libreoffice.org/download/download/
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

### Feature Availability

FFmpeg and LibreOffice are not required to start the application or use ZIP Tools and File Sorter. They are needed only for the corresponding File Converter operations.

## Installation

From the `main/` repository root:

1. Create or activate the existing `.venv` environment.
2. Install the Python requirements.
3. Install LibreOffice and/or FFmpeg only if the related conversion features are needed.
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

The suite covers ZIP archives, File Sorter behavior, File Converter format detection, text and image conversion, PDF text and page output, LibreOffice document conversion, FFmpeg audio conversion, MKV audio extraction, unsupported combinations, overwrite protection, tool availability, and missing sources.

## Project Structure

```text
main/
│
├── main.py
├── README.md
├── requirements.txt
├── .gitignore
├── app/
│   ├── main_window.py
│   ├── modules/
│   │   ├── zip_tools/
│   │   │   ├── ui/
│   │   │   └── services/
│   │   ├── file_sorter/
│   │   │   ├── ui/
│   │   │   └── services/
│   │   └── file_converter/
│   │       ├── ui/
│   │       └── services/
│   ├── shared/
│   ├── resources/
│   └── config/
└── tests/
    └── modules/
        ├── zip_tools/
        ├── file_sorter/
        └── file_converter/
```

## Development Status

**Current Stage:** Application Foundation, ZIP Tools, File Sorter, and File Converter

The application window, horizontal module navigation, ZIP Maker, ZIP Extractor, File Sorter, File Converter, background processing, file safety checks, and automated module tests are implemented and verified.

Remaining utility modules will be developed and tested incrementally.