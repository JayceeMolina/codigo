from pathlib import Path

# Maximum allowed file size (1 MB)
MAX_FILE_SIZE = 1_048_576

# Supported source file extensions
SUPPORTED_EXTENSIONS = {".py"}


def read_file(file_path: str) -> str:
    # Convert the provided path into a Path object
    path = Path(file_path)

    # Check whether the path exists
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    # Ensure the path points to a file
    if not path.is_file():
        raise ValueError(f"Path is not a file: {file_path}")

    # Validate the file extension
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {path.suffix}")

    # Check whether the file exceeds the size limit
    if path.stat().st_size > MAX_FILE_SIZE:
        raise ValueError(f"File exceeds the 1 MB size limit: {file_path}")

    try:
        # Read the file contents using UTF-8 encoding
        content = path.read_text(encoding="utf-8")
        return content

    except UnicodeDecodeError:
        # Handle files that cannot be decoded as UTF-8
        raise ValueError(f"Unable to read file as UTF-8: {file_path}")
