import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from codigo.ingestion.file_reader import SUPPORTED_EXTENSIONS

# Directory names skipped at any depth
EXCLUDED_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules"}


@dataclass
class FileChanges:
    """Relative file paths grouped by their change status."""

    new: list[str]
    modified: list[str]
    unchanged: list[str]
    deleted: list[str]


def _raise_error(error: OSError) -> None:
    # os.walk ignores errors by default. An unreadable folder would then
    # make its files look deleted, so stop the scan instead.
    raise error


# Input:  Path("codebases/server-monitor/monitor.py")
# Output: "9f86d081884c7d65..." (64 hexadecimal characters)
def hash_file(path: Path) -> str:
    """Return the SHA-256 hash of a file's raw bytes."""

    return hashlib.sha256(path.read_bytes()).hexdigest()


# Input:  "codebases/server-monitor"
# Output: {
#     "monitor.py": "9f86d081...",
#     "tests/test_monitor.py": "60303ae2...",
# }
def scan_directory(directory: str) -> dict[str, str]:
    """Map each supported file's relative path to its SHA-256 hash."""

    root = Path(directory).resolve()

    if not root.is_dir():
        raise ValueError(f"Path is not a directory: {directory}")

    file_hashes = {}

    for current_dir, dir_names, file_names in os.walk(root, onerror=_raise_error):
        # Editing dir_names in place stops os.walk from entering excluded folders.
        dir_names[:] = sorted(d for d in dir_names if d not in EXCLUDED_DIRS)

        for file_name in sorted(file_names):
            path = Path(current_dir) / file_name

            # Skip unsupported types and symlinks, which may point outside the project.
            if path.suffix.lower() not in SUPPORTED_EXTENSIONS or path.is_symlink():
                continue

            # as_posix() gives "tests/test_monitor.py" on both Windows and Linux.
            relative_path = path.relative_to(root).as_posix()
            file_hashes[relative_path] = hash_file(path)

    return file_hashes


# Input:
#     current  = {"monitor.py": "bbb", "config.py": "ccc", "alerts.py": "ddd"}
#     previous = {"monitor.py": "aaa", "config.py": "ccc", "logger.py": "eee"}
#
# Output:
#     FileChanges(
#         new=["alerts.py"],
#         modified=["monitor.py"],
#         unchanged=["config.py"],
#         deleted=["logger.py"],
#     )
#
# A renamed file appears as its old path in deleted and its new path in new.
def detect_changes(
    current: dict[str, str],
    previous: dict[str, str],
) -> FileChanges:
    """Compare the current scan with the previously indexed file hashes."""

    shared = current.keys() & previous.keys()

    return FileChanges(
        new=sorted(current.keys() - previous.keys()),
        modified=sorted(p for p in shared if current[p] != previous[p]),
        unchanged=sorted(p for p in shared if current[p] == previous[p]),
        deleted=sorted(previous.keys() - current.keys()),
    )
