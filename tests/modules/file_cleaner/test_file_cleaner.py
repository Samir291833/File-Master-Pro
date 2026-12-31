from pathlib import Path
import csv
import os
import time

import pytest

from app.modules.file_cleaner.services.file_cleaner_service import FileCleanerService


def test_scan_finds_temporary_files(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "cache.tmp").write_text("temporary", encoding="utf-8")

    report = FileCleanerService().scan(source, True, False, None, None, False)

    assert any(item.category == "Temporary" and item.path.name == "cache.tmp" for item in report.items)


def test_custom_temporary_patterns(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "backup.notes").write_text("custom", encoding="utf-8")

    report = FileCleanerService().scan(source, True, False, None, None, False, "*.notes")

    assert any(item.category == "Temporary" for item in report.items)


def test_scan_finds_exact_duplicates_by_content(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "first.txt").write_text("same content", encoding="utf-8")
    (source / "second.txt").write_text("same content", encoding="utf-8")

    report = FileCleanerService().scan(source, False, True, None, None, False)

    duplicates = [item for item in report.items if item.category == "Duplicate"]
    assert len(duplicates) == 2


def test_duplicate_names_are_not_duplicates_by_name(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "same.txt").write_text("first", encoding="utf-8")
    (source / "same.txt").write_text("second", encoding="utf-8")

    report = FileCleanerService().scan(source, False, True, None, None, False)

    assert not [item for item in report.items if item.category == "Duplicate"]


def test_scan_finds_old_files(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    old_file = source / "old.txt"
    old_file.write_text("old", encoding="utf-8")
    old_timestamp = time.time() - (40 * 86400)
    os.utime(old_file, (old_timestamp, old_timestamp))

    report = FileCleanerService().scan(source, False, False, 30, None, False)

    assert any(item.category == "Older" for item in report.items)


def test_scan_finds_large_files(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "large.bin").write_bytes(b"x" * (2 * 1024 * 1024))

    report = FileCleanerService().scan(source, False, False, None, 1, False)

    assert any(item.category == "Large" for item in report.items)


def test_scan_finds_empty_directories(tmp_path: Path) -> None:
    source = tmp_path / "source"
    (source / "empty" / "nested").mkdir(parents=True)

    report = FileCleanerService().scan(source, False, False, None, None, True)

    assert source / "empty" / "nested" in report.empty_directories


def test_scan_is_non_destructive(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    file_path = source / "cache.tmp"
    file_path.write_text("temporary", encoding="utf-8")

    FileCleanerService().scan(source, True, True, None, None, True)

    assert file_path.exists()


def test_separate_folder_retains_unselected_files(tmp_path: Path) -> None:
    source = tmp_path / "source"
    (source / "nested").mkdir(parents=True)
    selected = source / "delete.txt"
    retained = source / "nested" / "keep.txt"
    selected.write_text("delete", encoding="utf-8")
    retained.write_text("keep", encoding="utf-8")

    item = __import__("app.modules.file_cleaner.services.file_cleaner_service", fromlist=["CleanerItem"]).CleanerItem(selected, "Temporary", selected.stat().st_size, selected.stat().st_mtime)
    from app.modules.file_cleaner.services.file_cleaner_service import CleanerItem

    destination = tmp_path / "output"
    report = FileCleanerService().clean_selected(source, [CleanerItem(selected, "Temporary", selected.stat().st_size, selected.stat().st_mtime)], True, destination)

    output = destination / "source_retained"
    assert selected.exists()
    assert (output / "nested" / "keep.txt").exists()
    assert report.output_directory == output


def test_separate_folder_copies_all_unselected_files(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    keep_one = source / "keep-one.txt"
    keep_two = source / "keep-two.txt"
    keep_one.write_text("one", encoding="utf-8")
    keep_two.write_text("two", encoding="utf-8")

    report = FileCleanerService().clean_selected(source, [], True, tmp_path / "output")

    output = tmp_path / "output" / "source_retained"
    assert (output / "keep-one.txt").exists()
    assert (output / "keep-two.txt").exists()
    assert report.successful == 2


def test_export_csv(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    file_path = source / "file.tmp"
    file_path.write_text("temp", encoding="utf-8")
    report = FileCleanerService().scan(source, True, False, None, None, False)

    output = tmp_path / "results.csv"
    result = FileCleanerService().export_csv(report, output)

    assert result == output
    with output.open("r", newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    assert rows[0][0] == "Category"
    assert any(row[0] == "Temporary" for row in rows[1:])


def test_missing_source(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        FileCleanerService().scan(tmp_path / "missing", True, False, None, None, False)


def test_cancelled_scan(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "file.txt").write_text("data", encoding="utf-8")

    with pytest.raises(InterruptedError):
        FileCleanerService().scan(source, True, True, None, None, True, cancelled=lambda: True)


def test_clean_to_recycle_bin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = tmp_path / "source"
    source.mkdir()
    file_path = source / "delete.tmp"
    file_path.write_text("delete", encoding="utf-8")

    moved: list[str] = []
    monkeypatch.setattr("app.modules.file_cleaner.services.file_cleaner_service.send2trash", moved.append)

    from app.modules.file_cleaner.services.file_cleaner_service import CleanerItem
    item = CleanerItem(file_path, "Temporary", file_path.stat().st_size, file_path.stat().st_mtime)
    report = FileCleanerService().clean_selected(source, [item], False)

    assert moved == [str(file_path)]
    assert report.successful == 1
