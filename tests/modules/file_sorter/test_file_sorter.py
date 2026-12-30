from pathlib import Path
import os

import pytest

from app.modules.file_sorter.services.file_sorter_service import FileSorterService


def test_copy_mode_by_extension_preserves_source(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "one.txt").write_text("one", encoding="utf-8")
    (source / "two.pdf").write_text("two", encoding="utf-8")

    destination = tmp_path / "copies"
    report = FileSorterService().sort_directory(
        source,
        "File type or extension",
        True,
        False,
        destination,
    )

    output = destination / "source"
    assert report.output == output
    assert report.processed == 2
    assert report.organized == 2
    assert (source / "one.txt").exists()
    assert (source / "two.pdf").exists()
    assert (output / "TXT" / "one.txt").exists()
    assert (output / "PDF" / "two.pdf").exists()
    assert not (output / "one.txt").exists()
    assert not (output / "two.pdf").exists()


def test_move_mode_by_first_letter(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "alpha.txt").write_text("alpha", encoding="utf-8")
    (source / "Beta.txt").write_text("beta", encoding="utf-8")

    report = FileSorterService().sort_directory(
        source,
        "First letter of filename",
        True,
        True,
    )

    assert report.processed == 2
    assert report.organized == 2
    assert (source / "A" / "alpha.txt").exists()
    assert (source / "B" / "Beta.txt").exists()


def test_move_mode_by_date_modified(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    file_path = source / "dated.txt"
    file_path.write_text("dated", encoding="utf-8")
    os.utime(file_path, (1704067200, 1704067200))

    report = FileSorterService().sort_directory(
        source,
        "Date modified",
        True,
        True,
    )

    assert report.organized == 1
    assert (source / "2024-01" / "dated.txt").exists()


def test_category_folders_disabled_leaves_files_directly(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "one.txt").write_text("one", encoding="utf-8")

    report = FileSorterService().sort_directory(
        source,
        "File type or extension",
        False,
        True,
    )

    assert report.processed == 1
    assert report.organized == 1
    assert (source / "one.txt").exists()


def test_copy_mode_category_disabled_creates_unchanged_copy(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "one.txt").write_text("one", encoding="utf-8")

    report = FileSorterService().sort_directory(
        source,
        "First letter of filename",
        False,
        False,
        tmp_path / "copies",
    )

    assert report.processed == 1
    assert (tmp_path / "copies" / "source" / "one.txt").exists()


def test_duplicate_names_get_safe_suffix_in_move_mode(tmp_path: Path) -> None:
    source = tmp_path / "source"
    (source / "A").mkdir(parents=True)
    (source / "alpha.txt").write_text("root", encoding="utf-8")
    (source / "A" / "alpha.txt").write_text("existing", encoding="utf-8")

    report = FileSorterService().sort_directory(
        source,
        "First letter of filename",
        True,
        True,
    )

    assert report.organized == 2
    assert (source / "A" / "alpha.txt").exists()
    assert (source / "A" / "alpha (1).txt").exists() or (source / "A" / "alpha (2).txt").exists()


def test_existing_copy_requires_overwrite_confirmation(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "one.txt").write_text("one", encoding="utf-8")
    destination = tmp_path / "copies"
    (destination / "source").mkdir(parents=True)

    with pytest.raises(FileExistsError):
        FileSorterService().sort_directory(
            source,
            "File type or extension",
            True,
            False,
            destination,
        )


def test_explicit_overwrite_replaces_copy(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "one.txt").write_text("one", encoding="utf-8")
    destination = tmp_path / "copies"
    (destination / "source").mkdir(parents=True)
    (destination / "source" / "old.txt").write_text("old", encoding="utf-8")

    report = FileSorterService().sort_directory(
        source,
        "File type or extension",
        True,
        False,
        destination,
        overwrite=True,
    )

    assert report.output == destination / "source"
    assert not (destination / "source" / "old.txt").exists()


def test_destination_inside_source_is_rejected(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "one.txt").write_text("one", encoding="utf-8")

    with pytest.raises(ValueError, match="inside the source"):
        FileSorterService().sort_directory(
            source,
            "File type or extension",
            True,
            False,
            source / "copies",
        )


def test_missing_source_directory(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        FileSorterService().sort_directory(
            tmp_path / "missing",
            "File type or extension",
            True,
            True,
        )


def test_unsupported_sort_method(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()

    with pytest.raises(ValueError, match="Unsupported sorting method"):
        FileSorterService().sort_directory(source, "Unknown", True, True)


def test_cancelled_copy_removes_staging_and_output(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "one.txt").write_text("one", encoding="utf-8")

    with pytest.raises(InterruptedError):
        FileSorterService().sort_directory(
            source,
            "File type or extension",
            True,
            False,
            tmp_path / "copies",
            cancelled=lambda: True,
        )

    assert not list((tmp_path / "copies").glob(".source.sort-*"))
    assert not (tmp_path / "copies" / "source").exists()


def test_progress_callback_reports_operation(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "one.txt").write_text("one", encoding="utf-8")
    updates: list[tuple[int, str]] = []

    FileSorterService().sort_directory(
        source,
        "File type or extension",
        True,
        True,
        progress=lambda value, message: updates.append((value, message)),
    )

    assert updates
    assert updates[-1][0] == 100
