from pathlib import Path
import zipfile

import pyzipper
import pytest

from app.modules.zip_tools.services.zip_creator import ZipCreator
from app.modules.zip_tools.services.zip_extractor import (
    IncorrectPasswordError,
    UnsafeArchiveError,
    ZipExtractor,
)


def test_create_archive_from_individual_file(tmp_path: Path) -> None:
    source = tmp_path / "report.txt"
    source.write_text("sample report", encoding="utf-8")
    output = tmp_path / "report.zip"

    result = ZipCreator().create([source], output, "Medium")

    assert result == output.resolve()
    with zipfile.ZipFile(output) as archive:
        assert archive.namelist() == ["report.txt"]
        assert archive.read("report.txt") == b"sample report"


def test_create_archive_from_folder_preserves_structure(tmp_path: Path) -> None:
    folder = tmp_path / "documents"
    (folder / "nested").mkdir(parents=True)
    (folder / "nested" / "note.txt").write_text("nested", encoding="utf-8")

    output = tmp_path / "documents.zip"
    ZipCreator().create([folder], output, "High")

    with zipfile.ZipFile(output) as archive:
        assert "documents/nested/note.txt" in archive.namelist()


def test_create_archive_from_multiple_files_and_folders(tmp_path: Path) -> None:
    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"
    folder = tmp_path / "extra"
    first.write_text("first", encoding="utf-8")
    second.write_text("second", encoding="utf-8")
    folder.mkdir()
    (folder / "inside.txt").write_text("inside", encoding="utf-8")

    output = tmp_path / "one.zip"
    ZipCreator().create([first, second, folder], output, "Low")

    with zipfile.ZipFile(output) as archive:
        names = set(archive.namelist())
        assert {"first.txt", "second.txt", "extra/inside.txt"} <= names


@pytest.mark.parametrize(
    ("level", "expected_type"),
    [("Low", zipfile.ZIP_STORED), ("Medium", zipfile.ZIP_DEFLATED), ("High", zipfile.ZIP_DEFLATED)],
)
def test_compression_settings(tmp_path: Path, level: str, expected_type: int) -> None:
    source = tmp_path / "data.txt"
    source.write_text("compression" * 100, encoding="utf-8")
    output = tmp_path / f"{level}.zip"

    ZipCreator().create([source], output, level)

    with zipfile.ZipFile(output) as archive:
        assert archive.getinfo("data.txt").compress_type == expected_type


def test_password_protected_archive_creation_and_extraction(tmp_path: Path) -> None:
    source = tmp_path / "secret.txt"
    source.write_text("classified", encoding="utf-8")
    archive_path = tmp_path / "secret.zip"

    ZipCreator().create([source], archive_path, "High", password="secret-password")

    destination = tmp_path / "output"
    ZipExtractor().extract(archive_path, destination, password="secret-password")
    assert (destination / "secret.txt").read_text(encoding="utf-8") == "classified"


def test_incorrect_password(tmp_path: Path) -> None:
    source = tmp_path / "secret.txt"
    source.write_text("classified", encoding="utf-8")
    archive_path = tmp_path / "secret.zip"
    ZipCreator().create([source], archive_path, "Medium", password="right-password")

    with pytest.raises(IncorrectPasswordError):
        ZipExtractor().extract(archive_path, tmp_path / "wrong-output", password="wrong-password")


def test_valid_archive_extraction(tmp_path: Path) -> None:
    archive_path = tmp_path / "valid.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("folder/file.txt", "valid")

    destination = tmp_path / "valid-output"
    ZipExtractor().extract(archive_path, destination)

    assert (destination / "folder" / "file.txt").read_text(encoding="utf-8") == "valid"


def test_invalid_zip_file(tmp_path: Path) -> None:
    invalid = tmp_path / "invalid.zip"
    invalid.write_text("not a zip", encoding="utf-8")

    with pytest.raises(zipfile.BadZipFile):
        ZipExtractor().extract(invalid, tmp_path / "output")


def test_duplicate_archive_entries_are_rejected(tmp_path: Path) -> None:
    archive_path = tmp_path / "duplicates.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("same.txt", "one")
        archive.writestr("same.txt", "two")

    with pytest.raises(ValueError, match="Duplicate archive entry"):
        ZipExtractor().extract(archive_path, tmp_path / "output")


def test_existing_destination_file_requires_overwrite(tmp_path: Path) -> None:
    archive_path = tmp_path / "existing.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("existing.txt", "new")

    destination = tmp_path / "output"
    destination.mkdir()
    (destination / "existing.txt").write_text("old", encoding="utf-8")

    with pytest.raises(FileExistsError):
        ZipExtractor().extract(archive_path, destination, overwrite=False)

    assert (destination / "existing.txt").read_text(encoding="utf-8") == "old"


def test_explicit_overwrite_replaces_existing_destination_file(tmp_path: Path) -> None:
    archive_path = tmp_path / "existing.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("existing.txt", "new")

    destination = tmp_path / "output"
    destination.mkdir()
    (destination / "existing.txt").write_text("old", encoding="utf-8")

    ZipExtractor().extract(archive_path, destination, overwrite=True)

    assert (destination / "existing.txt").read_text(encoding="utf-8") == "new"


@pytest.mark.parametrize("entry_name", ["../outside.txt", "folder/../../outside.txt", "/absolute.txt"])
def test_zip_slip_is_blocked(tmp_path: Path, entry_name: str) -> None:
    archive_path = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr(entry_name, "unsafe")

    destination = tmp_path / "output"
    with pytest.raises(UnsafeArchiveError):
        ZipExtractor().extract(archive_path, destination)

    assert not (tmp_path / "outside.txt").exists()


def test_missing_source_is_reported(tmp_path: Path) -> None:
    missing = tmp_path / "missing.txt"

    with pytest.raises(FileNotFoundError, match="Source no longer exists"):
        ZipCreator().create([missing], tmp_path / "output.zip", "Medium")


def test_existing_output_requires_confirmation_at_service_boundary(tmp_path: Path) -> None:
    source = tmp_path / "source.txt"
    source.write_text("source", encoding="utf-8")
    output = tmp_path / "output.zip"
    output.write_bytes(b"existing")

    with pytest.raises(FileExistsError):
        ZipCreator().create([source], output, "Medium")


def test_cancelled_creation_removes_temporary_output(tmp_path: Path) -> None:
    source = tmp_path / "source.txt"
    source.write_text("source", encoding="utf-8")

    with pytest.raises(InterruptedError):
        ZipCreator().create(
            [source],
            tmp_path / "cancelled.zip",
            "Medium",
            cancelled=lambda: True,
        )

    assert not (tmp_path / "cancelled.zip.tmp").exists()
    assert not (tmp_path / "cancelled.zip").exists()


def test_cancelled_extraction_removes_staging_directory(tmp_path: Path) -> None:
    archive_path = tmp_path / "valid.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("file.txt", "valid")

    with pytest.raises(InterruptedError):
        ZipExtractor().extract(
            archive_path,
            tmp_path / "output",
            cancelled=lambda: True,
        )

    assert not list(tmp_path.glob(".output.extract-*"))
