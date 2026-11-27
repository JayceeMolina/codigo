from typing import Any

from codigo.embeddings.embedder import embed_chunks
from codigo.ingestion.chunker import CodeChunk, chunk_python_code
from codigo.ingestion.file_reader import read_file
from codigo.retrieval.retriever import retrieve_chunks
from codigo.storage.vector_db import store_chunks


def ingest_file(file_path: str) -> list[tuple[CodeChunk, list[float]]]:
    """Read, chunk, embed, and store a Python source file."""

    source_code = read_file(file_path)
    chunks = chunk_python_code(source_code)
    embedded_chunks = embed_chunks(chunks)

    stored_count = store_chunks(embedded_chunks, file_path)
    print(f"Successfully stored {stored_count} code chunks.")

    return embedded_chunks


def search_code(
    query: str,
    n_results: int = 5,
) -> list[dict[str, Any]]:
    """Search for code chunks relevant to a user's query."""

    return retrieve_chunks(query, n_results)


# Run the ingestion workflow
if __name__ == "__main__":
    file_path = r"C:\Users\USER\Upskill\codigo\examples\monitor.py"
    chunks = ingest_file(file_path)

    for chunk, embedding in chunks:
        print(f"\nName: {chunk.name}")
        print(f"Type: {chunk.chunk_type}")
        print(f"Lines: {chunk.start_line}-{chunk.end_line}")
        print(f"Embedding dimensions: {len(embedding)}")
