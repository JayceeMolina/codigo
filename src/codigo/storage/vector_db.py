from pathlib import Path

import chromadb

from codigo.ingestion.chunker import CodeChunk

# Store the database in the project's root storage directory
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DB_PATH = PROJECT_ROOT / "storage" / "chroma"

COLLECTION_NAME = "code_chunks"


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
