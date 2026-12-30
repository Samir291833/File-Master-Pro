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

## Planned Modules

The following modules are represented in the application navigation but are not yet implemented:

- File Converter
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
- **Automated Testing:** pytest 9.2.0
- **Target Platform:** Windows

`requirements.txt` remains empty during the initial development stage. Development dependencies are installed directly in the project virtual environment.

## Installation

From the `main/` repository root, use the existing project virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pip install PySide6==6.12.1 pyzipper==0.4.0 pytest==9.2.0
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

The suite covers archive creation and extraction, compression settings, encrypted archives, incorrect passwords, invalid ZIP files, duplicate entries, overwrites, ZIP Slip protection, missing sources, cancellation cleanup, File Sorter copy/move behavior, sorting methods, category folders, duplicate names, and destination safety.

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
│   │   └── file_sorter/
│   │       ├── ui/
│   │       └── services/
│   ├── shared/
│   ├── resources/
│   └── config/
└── tests/
    └── modules/
        ├── zip_tools/
        └── file_sorter/
```

## Development Status

**Current Stage:** Application Foundation, ZIP Tools, and File Sorter

The application window, horizontal module navigation, ZIP Maker, ZIP Extractor, File Sorter, background processing, file safety checks, and automated module tests are implemented and verified.

Remaining utility modules will be developed and tested incrementally.