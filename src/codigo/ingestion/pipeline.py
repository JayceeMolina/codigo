import sys
from pathlib import Path
from typing import Any

import ollama

from codigo.embeddings.embedder import embed_chunks
from codigo.ingestion.chunker import chunk_python_code
from codigo.ingestion.file_manager import FileChanges, detect_changes, scan_directory
from codigo.ingestion.file_reader import read_file
from codigo.retrieval.retriever import retrieve_chunks
from codigo.storage.vector_db import (
    delete_file_chunks,
    get_indexed_hashes,
    replace_file_chunks,
)


# Input:  directory = "examples"
#
# Output: FileChanges(new=["monitor.py"], modified=[], unchanged=[], deleted=[])
#
# Flow: scan folder -> compare hashes -> delete removed files
#       -> read, chunk, embed, and store new or modified files
def ingest_directory(directory: str) -> FileChanges:
    """Index the new and modified files of a project and remove deleted ones."""

    # root         = Path(r"C:\Users\USER\Upskill\codigo\examples")
    # project_root = r"C:\Users\USER\Upskill\codigo\examples"
    root = Path(directory).resolve()
    project_root = str(root)

    # Files on disk right now.
    # current = {"monitor.py": "aa5c90b2...dadf74"}
    current = scan_directory(project_root)

    # Files already stored in ChromaDB.
    # First run:  previous = {}
    # Second run: previous = {"monitor.py": "aa5c90b2...dadf74"}
    previous = get_indexed_hashes(project_root)

    # First run:  changes.new       = ["monitor.py"]
    # Second run: changes.unchanged = ["monitor.py"]
    changes = detect_changes(current, previous)

    # Example: changes.deleted = ["logger.py"] -> its chunks leave ChromaDB.
    for source_file in changes.deleted:
        delete_file_chunks(project_root, source_file)

    # Unchanged files are not read or embedded again.
    # ["alerts.py"] + ["monitor.py"] -> ["alerts.py", "monitor.py"]
    for source_file in changes.new + changes.modified:
        try:
            # root / source_file = r"C:\...\examples\monitor.py"
            # source_code = "import platform\nimport time\n..."
            source_code = read_file(str(root / source_file))

            # chunks = [CodeChunk(name="get_cpu_usage", chunk_type="function",
            #                     start_line=10, end_line=11, content="def ..."), ...]
            chunks = chunk_python_code(source_code)
        except (OSError, ValueError) as error:
            # A previously indexed version stays until the file can be processed.
            print(f"Skipped {source_file}: {error}")
            continue

        # Embedding happens before replacement, so an Ollama failure
        # leaves the old chunks untouched.
        # source_file = "monitor.py" is added to each chunk's embedding text.
        # embedded_chunks = [(CodeChunk(name="get_cpu_usage", ...), [0.12, -0.34, ...])]
        try:
            embedded_chunks = embed_chunks(chunks, source_file)
        except ollama.ResponseError as error:
            # 404 means the model is not downloaded, so every file would fail.
            if error.status_code == 404:
                raise

            # Ollama rejected this file, e.g. a chunk too long to embed.
            # Its new hash is not stored, so the next run tries it again.
            # Output: "Skipped big_file.py: <Ollama error message>"
            print(f"Skipped {source_file}: {error}")
            continue

        # current[source_file] = "aa5c90b2...dadf74"
        # stored_count = 9
        stored_count = replace_file_chunks(
            project_root,
            source_file,
            current[source_file],
            embedded_chunks,
        )
        print(f"Ingested {source_file}: {stored_count} code chunks.")

    return changes


# Input:  query = "Where is CPU usage calculated?", n_results = 5
#
# Output: [
#     {
#         "id": r"C:\...\examples:monitor.py:10:get_cpu_usage",
#         "content": "def get_cpu_usage():\n    return psutil.cpu_percent(1)",
#         "metadata": {"name": "get_cpu_usage", "source_file": "monitor.py", ...},
#         "distance": 0.399,
#     },
#     ...
# ]
def search_code(
    query: str,
    n_results: int = 5,
) -> list[dict[str, Any]]:
    """Search for code chunks relevant to a user's query."""

    return retrieve_chunks(query, n_results)


# Run the ingestion workflow
# Usage: python -m codigo.ingestion.pipeline examples
if __name__ == "__main__":
    # sys.argv = [r"C:\...\pipeline.py", "examples"]
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m codigo.ingestion.pipeline <directory>")

    # result = FileChanges(new=["monitor.py"], modified=[], unchanged=[], deleted=[])
    result = ingest_directory(sys.argv[1])

    # Output: "New: 1, Modified: 0, Unchanged: 0, Deleted: 0"
    print(
        f"\nNew: {len(result.new)}, Modified: {len(result.modified)}, "
        f"Unchanged: {len(result.unchanged)}, Deleted: {len(result.deleted)}"
    )
