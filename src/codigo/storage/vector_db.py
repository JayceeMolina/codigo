from datetime import datetime, timezone
from pathlib import Path

import chromadb

from codigo.ingestion.chunker import CodeChunk

# Store the database in the project's root storage directory
# __file__     = r"C:\Users\USER\Upskill\codigo\src\codigo\storage\vector_db.py"
# PROJECT_ROOT = r"C:\Users\USER\Upskill\codigo"  (three folders above storage\)
# DB_PATH      = r"C:\Users\USER\Upskill\codigo\storage\chroma"
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DB_PATH = PROJECT_ROOT / "storage" / "chroma"

COLLECTION_NAME = "code_chunks"


# Input:
#     embedded_chunks = [(CodeChunk(name="get_cpu_usage", ...), [0.12, -0.34, ...])]
#     source_file     = r"C:\Users\USER\Upskill\codigo\examples\monitor.py"
#
# Output: 9 (number of chunks saved for monitor.py)
def store_chunks(
    # embedded_chunks = [(CodeChunk(...), [0.12, -0.34, 0.56, ...]),]
    embedded_chunks: list[tuple[CodeChunk, list[float]]],
    source_file: str,  # source_file = r"C:\Users\USER\Upskill\codigo\examples\monitor.py"
) -> int:
    """Persist code chunks and their embeddings in ChromaDB."""

    if not embedded_chunks:
        return (
            0  # returns 0 because this function returns an integer because of -> int.
        )

    # chromadb.PersistentClient() creates a connection to a local ChromaDB database.
    client = chromadb.PersistentClient(path=str(DB_PATH))

    # Get the existing collection or create it if it doesn't exist.
    # collection = ChromaDB collection named "code_chunks".
    collection = client.get_or_create_collection(name=COLLECTION_NAME)

    ids = []
    documents = []
    metadatas = []
    embeddings = []

    # Convert the source file path into an absolute, resolved path.
    # Example: "C:your-path\monitor.py"
    source_path = str(Path(source_file).resolve())

    # Split each (CodeChunk, embedding) pair into four lists.
    # Position 0 in every list belongs to the same chunk:
    # ids[0]        = r"C:\...\examples\monitor.py:10:get_cpu_usage"
    # documents[0]  = "def get_cpu_usage():\n    return psutil.cpu_percent(1)"
    # embeddings[0] = [0.12, -0.34, 0.56, ...]  (768 numbers)
    # metadatas[0]  = {"name": "get_cpu_usage", "start_line": 10, ...}
    for chunk, embedding in embedded_chunks:
        ids.append(f"{source_path}:{chunk.start_line}:{chunk.name}")
        documents.append(chunk.content)
        embeddings.append(embedding)

        # Append the current chunk's metadata to the empty list.
        metadatas.append(
            {
                "name": chunk.name,
                "chunk_type": chunk.chunk_type,
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
                "source_file": source_path,
            }
        )
    # Send all prepared lists to ChromaDB as one batch.
    collection.upsert(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings,
    )

    return len(ids)


# Input:  nothing
# Output: the ChromaDB collection object named "code_chunks"
def _get_collection():
    """Open the persistent collection, creating it if it doesn't exist."""

    client = chromadb.PersistentClient(path=str(DB_PATH))
    return client.get_or_create_collection(name=COLLECTION_NAME)


# Input:  project_root = r"C:\Users\USER\Upskill\codigo\examples"
#
# Output: {"monitor.py": "aa5c90b2...dadf74"}
#         {} when nothing from this project is stored yet
def get_indexed_hashes(project_root: str) -> dict[str, str]:
    """Return the stored file hash of every indexed file in a project."""

    # Fetch only the metadata of this project's chunks.
    # results = {
    #     "ids": [r"C:\...\examples:monitor.py:10:get_cpu_usage", ...],
    #     "metadatas": [
    #         {"source_file": "monitor.py", "file_hash": "aa5c90b2...", ...},
    #         {"source_file": "monitor.py", "file_hash": "aa5c90b2...", ...},
    #     ],
    # }
    results = _get_collection().get(
        where={"project_root": project_root},
        include=["metadatas"],
    )

    file_hashes = {}

    # Many chunks share one file, so the same path appears several times.
    # 9 metadata entries for monitor.py -> {"monitor.py": "aa5c90b2..."}
    for metadata in results["metadatas"]:
        source_file = metadata["source_file"]  # "monitor.py"
        file_hash = metadata["file_hash"]  # "aa5c90b2...dadf74"

        # setdefault() saves the hash the first time a file appears,
        # then returns the saved hash for comparison.
        # Different hashes for one file mean an earlier replacement did not finish.
        # An empty hash never matches, so the file is processed again.
        if file_hashes.setdefault(source_file, file_hash) != file_hash:
            file_hashes[source_file] = ""

    return file_hashes


# Input:
#     collection   = ChromaDB collection "code_chunks"
#     project_root = r"C:\Users\USER\Upskill\codigo\examples"
#     source_file  = "monitor.py"
#
# Output: [
#     r"C:\...\examples:monitor.py:10:get_cpu_usage",
#     r"C:\...\examples:monitor.py:14:get_cpu_cores",
# ]
def _get_file_ids(collection, project_root: str, source_file: str) -> list[str]:
    """Return the IDs of all chunks stored for one file."""

    # "$and" requires both values to match, so a monitor.py
    # from another project is not selected.
    results = collection.get(
        where={
            "$and": [
                {"project_root": project_root},
                {"source_file": source_file},
            ]
        },
        include=[],  # IDs are always returned, nothing else is needed.
    )
    return results["ids"]


# Input:
#     project_root    = r"C:\Users\USER\Upskill\codigo\examples"
#     source_file     = "monitor.py"
#     file_hash       = "aa5c90b2...dadf74"
#     embedded_chunks = [(CodeChunk(name="get_cpu_usage", ...), [0.12, -0.34, ...])]
#
# Output: 9 (number of chunks now stored for this file)
#
# Flow: read old IDs -> save new chunks -> delete leftover old IDs
def replace_file_chunks(
    project_root: str,
    source_file: str,
    file_hash: str,
    embedded_chunks: list[tuple[CodeChunk, list[float]]],
) -> int:
    """Replace all stored chunks of one file with its latest chunks."""

    collection = _get_collection()

    # IDs stored before this update.
    # old_ids = [r"...:monitor.py:10:get_cpu_usage", r"...:monitor.py:14:get_cpu_cores"]
    old_ids = _get_file_ids(collection, project_root, source_file)

    # indexed_at = "2026-11-28T07:34:00.123456+00:00"
    indexed_at = datetime.now(timezone.utc).isoformat()

    ids = []
    documents = []
    metadatas = []
    embeddings = []

    # Split each (CodeChunk, embedding) pair into four lists.
    # Position 0 in every list belongs to the same chunk.
    for chunk, embedding in embedded_chunks:
        # r"C:\...\examples:monitor.py:10:get_cpu_usage"
        ids.append(f"{project_root}:{source_file}:{chunk.start_line}:{chunk.name}")

        # "def get_cpu_usage():\n    return psutil.cpu_percent(1)"
        documents.append(chunk.content)

        # [0.12, -0.34, 0.56, ...]
        embeddings.append(embedding)

        # source_file is now relative ("monitor.py"), and the project
        # folder is kept separately in project_root.
        metadatas.append(
            {
                "name": chunk.name,  # "get_cpu_usage"
                "chunk_type": chunk.chunk_type,  # "function"
                "start_line": chunk.start_line,  # 10
                "end_line": chunk.end_line,  # 11
                "project_root": project_root,  # r"C:\...\examples"
                "source_file": source_file,  # "monitor.py"
                "file_hash": file_hash,  # "aa5c90b2...dadf74"
                "indexed_at": indexed_at,  # "2026-11-28T07:34:00.123456+00:00"
            }
        )

    # Save the new chunks first, so a failed write keeps the old version.
    # upsert() updates an existing ID and inserts a new one.
    if ids:
        collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embeddings,
        )

    # Remove old chunks that were not overwritten by the upsert.
    # Example: get_cpu_cores moved from line 14 to line 18
    # old_ids   = ["...:10:get_cpu_usage", "...:14:get_cpu_cores"]
    # ids       = ["...:10:get_cpu_usage", "...:18:get_cpu_cores"]
    # stale_ids = ["...:14:get_cpu_cores"]
    stale_ids = list(set(old_ids) - set(ids))

    if stale_ids:
        collection.delete(ids=stale_ids)

    return len(ids)


# Input:  project_root = r"C:\Users\USER\Upskill\codigo\examples"
#         source_file  = "logger.py"
#
# Output: None (the file's chunks are removed from ChromaDB)
def delete_file_chunks(project_root: str, source_file: str) -> None:
    """Delete all stored chunks of a file that no longer exists."""

    collection = _get_collection()

    # ids = [r"C:\...\examples:logger.py:5:setup_logger"]
    ids = _get_file_ids(collection, project_root, source_file)

    # Skip the delete call when the file has no stored chunks.
    if ids:
        collection.delete(ids=ids)
