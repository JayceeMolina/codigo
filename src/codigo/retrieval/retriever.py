import re
from pathlib import Path
from typing import Any

import chromadb
import ollama

# Project and database configuration.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DB_PATH = PROJECT_ROOT / "storage" / "chroma"

COLLECTION_NAME = "code_chunks"
EMBEDDING_MODEL = "nomic-embed-text"
DEFAULT_N_RESULTS = 5

# Chunks farther than this from the question are treated as unrelated.
# A lower distance means a closer match. Measured on the server monitor codebase:
# "Where is the log file saved?" -> logger.py setup code 0.79 (kept)
# "Is there Flask API code?"     -> closest chunk 0.91 (rejected)
MAX_DISTANCE = 0.85

# Most chunks added because their function or class name appears in the question.
MAX_NAME_MATCHES = 3

# Any run of letters, digits and underscores: "load_dotenv", "DotEnv", "What"
_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


# Input:  "What does load_dotenv do?"       -> Output: ["load_dotenv"]
#         "How does DotEnv.get work?"       -> Output: ["DotEnv"]  ("get" is a plain word)
#         "What does `run` do in the CLI?"  -> Output: ["run"]     (backticks name it)
#         "How do I get the CPU cores?"     -> Output: []          (ordinary words)
def _extract_names(query: str) -> list[str]:
    """Return the words of a question that are written like code names."""

    # Words inside backticks are always treated as names: `run`
    # backticked = ["run"]
    backticked = [
        word for text in re.findall(r"`([^`]+)`", query) for word in _WORD.findall(text)
    ]

    names = list(backticked)

    for word in _WORD.findall(query):
        # snake_case: "load_dotenv"
        has_underscore = "_" in word.strip("_")

        # CamelCase: "DotEnv" has a capital after its first letter.
        # "What" and "CPU" do not qualify.
        is_camel_case = any(c.isupper() for c in word[1:]) and any(
            c.islower() for c in word
        )

        if has_underscore or is_camel_case:
            names.append(word)

    # dict.fromkeys() removes repeated names and keeps their order.
    # Names under 3 characters cannot be searched reliably.
    return [name for name in dict.fromkeys(names) if len(name) >= 3]


# Input:  collection = the "code_chunks" collection, names = ["load_dotenv"]
#
# Output: [
#     {
#         "id": r"C:\...\python-dotenv:src/dotenv/main.py:431:load_dotenv",
#         "content": "def load_dotenv(\n    dotenv_path=None, ...",
#         "metadata": {"name": "load_dotenv", "chunk_type": "function", ...},
#         "distance": 0.0,
#     },
# ]
#
# A chunk matches when its code contains "def load_dotenv(" or "class DotEnv:".
# Distance 0.0 marks an exact name match instead of a similarity score.
def _find_chunks_by_name(collection: Any, names: list[str]) -> list[dict[str, Any]]:
    """Find the chunks that define the functions or classes named in a question."""

    if not names:
        return []

    # One condition per way a name can be defined.
    # ["def load_dotenv(", "class load_dotenv:", "class load_dotenv("]
    conditions = [
        {"$contains": definition}
        for name in names
        for definition in (f"def {name}(", f"class {name}:", f"class {name}(")
    ]

    results = collection.get(
        where_document=(conditions[0] if len(conditions) == 1 else {"$or": conditions}),
        limit=MAX_NAME_MATCHES,
        include=["documents", "metadatas"],
    )

    return [
        {"id": chunk_id, "content": document, "metadata": metadata, "distance": 0.0}
        for chunk_id, document, metadata in zip(
            results["ids"], results["documents"], results["metadatas"], strict=True
        )
    ]


def retrieve_chunks(
    query: str,
    n_results: int = DEFAULT_N_RESULTS,
) -> list[dict[str, Any]]:
    """Retrieve code chunks relevant to a user's query."""

    # Validate the user's question and requested result count.
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query cannot be empty.")

    if n_results < 1:
        raise ValueError("n_results must be at least 1.")

    query = query.strip()

    # Connect to the existing persistent ChromaDB database.
    client = chromadb.PersistentClient(path=str(DB_PATH))

    # Access the collection containing previously indexed code chunks.
    # Before the first ingestion it does not exist yet, so an empty one is
    # created instead of raising an error: count = 0 -> return [].
    collection = client.get_or_create_collection(name=COLLECTION_NAME)

    # Check whether any code chunks have been indexed.
    # Example: collection_count = 9
    collection_count = collection.count()

    if collection_count == 0:
        return []

    # Chunks that define a function or class named in the question.
    # "What does load_dotenv do?" -> the load_dotenv chunk, even when tests that
    # mention it sit closer in meaning.
    name_matches = _find_chunks_by_name(collection, _extract_names(query))

    # Convert the user's question into a 768-dimensional embedding.
    response = ollama.embed(
        model=EMBEDDING_MODEL,
        input=query,
    )

    # Example response:
    # response = {
    #     "embeddings": [
    #         [0.12, -0.34, 0.56, ...]
    #     ]
    # }
    #
    # Extract the first (and only) query embedding.
    # query_embedding = [0.12, -0.34, 0.56, ...]
    embeddings = response["embeddings"]

    if not embeddings:
        raise RuntimeError("Ollama returned no query embeddings.")

    query_embedding = embeddings[0]

    # Search ChromaDB for the closest code embeddings.
    # Limit results to the requested count or available records,
    # whichever is smaller.
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(n_results, collection_count),
        include=["documents", "metadatas", "distances"],
    )

    # Example ChromaDB response:
    # results = {
    #     "ids": [[r"C:\...\examples:monitor.py:10:get_cpu_usage",
    #              r"C:\...\examples:monitor.py:20:check_cpu_alert"]],
    #     "documents": [["def get_cpu_usage(): ...", "def check_cpu_alert(): ..."]],
    #     "metadatas": [[
    #         {"name": "get_cpu_usage", "chunk_type": "function",
    #          "start_line": 10, "end_line": 11, "source_file": "monitor.py"},
    #         {"name": "check_cpu_alert", "chunk_type": "function",
    #          "start_line": 20, "end_line": 29, "source_file": "monitor.py"}
    #     ]],
    #     "distances": [[0.399, 0.505]]
    # }
    #
    # [0] accesses the first query's results because we submitted one question.

    # Combine corresponding IDs, code, metadata, and distances.
    # Keep only the chunks within MAX_DISTANCE:
    # "Where is the log file saved?"
    # distances = [0.76, 0.79, 0.81, 0.87, 0.87] -> keeps 0.76, 0.79, and 0.81
    # "How do I send an email?"
    # distances = [1.11, 1.11, 1.12, 1.13, 1.14] -> keeps nothing: []
    retrieved_chunks = [
        {
            "id": chunk_id,
            "content": document,
            "metadata": metadata,
            "distance": distance,
        }
        for chunk_id, document, metadata, distance in zip(
            results["ids"][0],
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
            strict=True,
        )
        if distance <= MAX_DISTANCE
    ]

    # Name matches come first, then the closest chunks by meaning without
    # repeating a chunk. At most n_results chunks are returned.
    # name_matches   = [load_dotenv]
    # retrieved      = [test_load_dotenv_file_stream, DotEnv, __all__]
    # -> [load_dotenv, test_load_dotenv_file_stream, DotEnv, __all__]
    matched_ids = {chunk["id"] for chunk in name_matches}
    retrieved_chunks = (
        name_matches
        + [chunk for chunk in retrieved_chunks if chunk["id"] not in matched_ids]
    )[:n_results]

    # Example output:
    # retrieved_chunks = [
    #     {
    #         "id": r"C:\...\examples:monitor.py:10:get_cpu_usage",
    #         "content": "def get_cpu_usage(): ...",
    #         "metadata": {
    #             "name": "get_cpu_usage",
    #             "chunk_type": "function",
    #             "start_line": 10,
    #             "end_line": 11,
    #             "source_file": "monitor.py"
    #         },
    #         "distance": 0.399
    #     },
    #     {...}
    # ]
    #
    # Each dictionary represents one retrieved code chunk.
    # This list is passed to generate_answer() in assistant.py.
    return retrieved_chunks


# Run a standalone retrieval check during development.
if __name__ == "__main__":
    query = "Where is CPU usage calculated?"

    results = retrieve_chunks(query)

    print(f"\nQuestion: {query}")

    if not results:
        print("\nNo code chunks found.")
    else:
        for result in results:
            print(f"\nID: {result['id']}")
            print(f"Name: {result['metadata']['name']}")
            print(f"Type: {result['metadata']['chunk_type']}")
            print(f"Source: {result['metadata']['source_file']}")
            print(
                f"Lines: {result['metadata']['start_line']}-"
                f"{result['metadata']['end_line']}"
            )
            print(f"Distance: {result['distance']:.4f}")
            print(f"Code:\n{result['content']}")
