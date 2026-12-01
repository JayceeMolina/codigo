from pathlib import Path

# Maximum allowed file size (1 MB)
MAX_FILE_SIZE = 1_048_576

# Supported source file extensions
SUPPORTED_EXTENSIONS = {".py"}


# Input:  file_path = r"C:\Users\USER\Upskill\codigo\examples\monitor.py"
#
# Output: "import platform\nimport time\n\nimport psutil\n..."
#         (the whole file as one string)
#
# Raises: FileNotFoundError or ValueError when the file cannot be used
#
# Flow: path -> check existence, type, extension, size -> decode as UTF-8
def read_file(file_path: str) -> str:
    """Validate a source file and return its contents as text."""

    # Convert the provided path into a Path object
    # path = Path(r"C:\...\examples\monitor.py")
    path = Path(file_path)

    # Check whether the path exists
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    # Ensure the path points to a file
    if not path.is_file():
        raise ValueError(f"Path is not a file: {file_path}")

    # Validate the file extension
    # "monitor.PY" -> path.suffix.lower() = ".py"
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {path.suffix}")

    # Check whether the file exceeds the size limit
    # path.stat().st_size = 4610 (bytes)
    if path.stat().st_size > MAX_FILE_SIZE:
        raise ValueError(f"File exceeds the 1 MB size limit: {file_path}")

    try:
        # Read the file contents using UTF-8 encoding
        # "utf-8-sig" also removes the BOM that some Windows editors add:
        # bytes on disk: b"\xef\xbb\xbfCPU_THRESHOLD = 80"
        # content:       "CPU_THRESHOLD = 80"
        # Files without a BOM are read exactly as before.
        content = path.read_text(encoding="utf-8-sig")
        return content

    except UnicodeDecodeError as error:
        # Handle files that cannot be decoded as UTF-8
        raise ValueError(f"Unable to read file as UTF-8: {file_path}") from error
