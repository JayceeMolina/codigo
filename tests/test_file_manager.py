import hashlib

import pytest

from codigo.ingestion.file_manager import detect_changes, scan_directory


def test_detect_changes():
    # {relative_path: hash} on disk now, and as stored in ChromaDB
    current = {"monitor.py": "bbb", "config.py": "ccc", "alerts.py": "ddd"}
    previous = {"monitor.py": "aaa", "config.py": "ccc", "logger.py": "eee"}

    changes = detect_changes(current, previous)

    assert changes.new == ["alerts.py"]  # only on disk
    assert changes.modified == ["monitor.py"]  # "aaa" -> "bbb"
    assert changes.unchanged == ["config.py"]  # same hash
    assert changes.deleted == ["logger.py"]  # only in ChromaDB


def test_scan_supported_files_only(tmp_path):
    # Project folder:
    #   monitor.py
    #   notes.txt                  (unsupported type)
    #   tests/test_monitor.py
    #   .venv/library.py           (excluded folder)
    (tmp_path / "tests").mkdir()
    (tmp_path / ".venv").mkdir()
    (tmp_path / "monitor.py").write_bytes(b"print(1)")
    (tmp_path / "notes.txt").write_bytes(b"notes")
    (tmp_path / "tests" / "test_monitor.py").write_bytes(b"print(2)")
    (tmp_path / ".venv" / "library.py").write_bytes(b"print(3)")

    file_hashes = scan_directory(str(tmp_path))

    # Output: {relative_path: SHA-256 of the file's bytes}
    assert file_hashes == {
        "monitor.py": hashlib.sha256(b"print(1)").hexdigest(),
        "tests/test_monitor.py": hashlib.sha256(b"print(2)").hexdigest(),
    }


def test_detect_edited_file(tmp_path):
    test_file = tmp_path / "config.py"

    # First scan:  {"config.py": hash of "CPU_THRESHOLD = 80"}
    test_file.write_bytes(b"CPU_THRESHOLD = 80")
    previous = scan_directory(str(tmp_path))

    # Second scan: {"config.py": hash of "CPU_THRESHOLD = 90"}
    test_file.write_bytes(b"CPU_THRESHOLD = 90")
    current = scan_directory(str(tmp_path))

    changes = detect_changes(current, previous)

    assert changes.modified == ["config.py"]
    assert changes.new == changes.unchanged == changes.deleted == []


def test_reject_missing_directory(tmp_path):
    # Define a path to a folder that does not exist
    missing = tmp_path / "missing"

    with pytest.raises(ValueError, match="Path is not a directory"):
        scan_directory(str(missing))
