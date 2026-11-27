import ollama

from codigo.ingestion.chunker import CodeChunk

# Embedding model used by Codigo
EMBEDDING_MODEL = "nomic-embed-text"


# Example input: One CodeChunk object
# CodeChunk(
#     name="get_cpu_usage",
#     chunk_type="function",
#     start_line=11,
#     end_line=12,
#     content="def get_cpu_usage():\n    return psutil.cpu_percent(interval=1)"
# )
#
# Example input: A list containing multiple CodeChunk objects
# chunks = [
#     CodeChunk(...),  # get_cpu_usage
#     CodeChunk(...),  # get_cpu_cores
#     CodeChunk(...),  # check_cpu_alert
# ]
#
# Expected output: A list of tuples pairing each CodeChunk with its embedding
# [
#     (CodeChunk(...), [0.12, -0.34, 0.56, ...]),
#     (CodeChunk(...), [0.23, -0.45, 0.67, ...]),
#     (CodeChunk(...), [0.31, -0.52, 0.78, ...])
# ]
def embed_chunks(chunks: list[CodeChunk]) -> list[tuple[CodeChunk, list[float]]]:
    """Generate embeddings for code chunks using Ollama."""

    # If chunks = [], return [] without sending a request to Ollama.
    if not chunks:
        return []

    # Extract the content attribute from every CodeChunk object.
    # chunk.content retrieves:
    # "def get_cpu_usage():\n    return psutil.cpu_percent(interval=1)"
    #
    # Example input sent to Ollama:
    # [
    #     "def get_cpu_usage(): ...",
    #     "def get_cpu_cores(): ...",
    #     "def check_cpu_alert(): ..."
    # ]
    response = ollama.embed(
        model=EMBEDDING_MODEL,
        input=[chunk.content for chunk in chunks],
    )

    # Extract the embedding vectors from Ollama's response.
    # embeddings = [
    #     [0.12, -0.34, 0.56, ...],  # get_cpu_usage
    #     [0.23, -0.45, 0.67, ...],  # get_cpu_cores
    #     [0.31, -0.52, 0.78, ...]   # check_cpu_alert
    # ]

    embeddings = response["embeddings"]
    # embeddings = [
    # [0.12, -0.34, 0.56, ...],
    # [0.23, -0.45, 0.67, ...],
    # [0.31, -0.52, 0.78, ...]
    # ]

    return list(zip(chunks, embeddings))
    # [
    #     (CodeChunk(...), [0.12, -0.34, 0.56, ...]),
    #     (CodeChunk(...), [0.23, -0.45, 0.67, ...]),
    #     (CodeChunk(...), [0.31, -0.52, 0.78, ...])
    # ]
