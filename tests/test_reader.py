import pytest

from codigo.ingestion.file_reader import read_file


def test_read_file(tmp_path):
    # Create a temporary Python file
    test_file = tmp_path / "sample.py"
    test_file.write_text('print("Hello World")', encoding="utf-8")

    # Read the file using Codigo's file reader
    content = read_file(str(test_file))

    # Verify that the returned contents match
    assert content == 'print("Hello World")'


def test_reject_unsupported_extension(tmp_path):
    # Create a temporary unsupported file
    test_file = tmp_path / "document.docx"
    test_file.write_text("Sample document", encoding="utf-8")

    # Verify that reading the file raises ValueError
    with pytest.raises(ValueError, match="Unsupported file type"):
        read_file(str(test_file))


def test_reject_large_file(tmp_path):
    # Create a file larger than 1 MB
    test_file = tmp_path / "large.py"
    test_file.write_text("A" * 1_048_577, encoding="utf-8")

    # Verify that oversized files are rejected
    with pytest.raises(ValueError, match="exceeds the 1 MB size limit"):
        read_file(str(test_file))


def test_reject_missing_file(tmp_path):
    # Define a path to a file that does not exist
    test_file = tmp_path / "missing.py"

    # Verify that missing files raise FileNotFoundError
    with pytest.raises(FileNotFoundError, match="File not found"):
        read_file(str(test_file))


def test_reject_directory(tmp_path):
    # Use the temporary directory itself as the input path
    directory = tmp_path

    # Verify that directories raise ValueError
    with pytest.raises(ValueError, match="Path is not a file"):
        read_file(str(directory))
