# Codigo

Codigo is a local-first code assistant. Ask questions about your own projects in plain English and get answers based on your actual source code, with the exact files and line numbers. It runs **entirely on your computer**: no cloud AI service, no API keys, and your code never leaves your machine.

```text
$ codigo ask "How is RAM usage measured?"

RAM usage is measured by the `get_ram_usage` function in `monitor.py`. It uses
`psutil.virtual_memory()` to get total, used, available and percent values,
formatted in GB.

Sources (retrieved context):
- my-project/tests/test_monitor.py (lines 16-19): test_ram_below_threshold
- my-project/monitor.py (lines 33-47): get_ram_usage
- my-project/monitor.py (lines 50-59): check_ram_alert
```

Codigo is aimed at developers, especially beginners, who want to understand, find and reuse code from their own projects.

## How it works

Codigo is a local Retrieval-Augmented Generation (RAG) assistant.

1. **Ingest:** it finds the source files in your project and splits them into pieces (imports, module settings, functions, classes, methods).
2. **Embed:** each piece is turned into a vector with a local embedding model and stored in a local ChromaDB database.
3. **Ask:** your question is turned into a vector, and the closest pieces of code are retrieved.
4. **Answer:** a local language model writes an answer using only that code. The file names and line numbers in the source list come from the database, not from the model.

If nothing in your code is close enough to the question, Codigo says so instead of guessing.

## Requirements

- **Python 3.11 or newer**
- **[Ollama](https://ollama.com/download)**, which runs the models locally. Windows, macOS and Linux are supported.
- About **3 GB of disk space** for the default models, and enough memory to run a 2-billion-parameter model (8 GB of RAM is a comfortable minimum). If your hardware can handle it, you can use bigger and better models. See [Configuration](#configuration).

## Installation

**1. Install Ollama** from <https://ollama.com/download> and make sure it is running. If you already have it, update it, because Codigo needs a recent version.

**2. Download the two default models:**

```bash
ollama pull nomic-embed-text
ollama pull qwen3.5:2b
```

| Model | Purpose |
| --- | --- |
| `nomic-embed-text` | Converts code and questions into vectors (768 dimensions) |
| `qwen3.5:2b` | Writes the answers |

These are only the defaults. You can use any other models Ollama offers, and bigger ones usually give better answers if your hardware can run them. See [Configuration](#configuration) for how to switch.

**3. Get Codigo and install it:**

```bash
git clone https://github.com/JayceeMolina/codigo.git
cd codigo
python -m venv .venv
```

Activate the virtual environment:

```powershell
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
source .venv/bin/activate
```

Then install Codigo:

```bash
pip install -e .
```

This installs Codigo and its dependencies (`chromadb` and `ollama`), and adds the `codigo` command.

- `-e` ("editable") links to your cloned folder instead of copying it, so code changes take effect immediately. Keep it, because Codigo stores its database inside the cloned folder.
- **Want to run the tests or work on the code?** Install with `pip install -e ".[dev]"` instead. The `[dev]` part also installs `pytest`.

**4. Check that it works:**

```bash
codigo --help
```

## Usage

### 1. Ingest your project

Pass the path of the folder that contains your code. It can be anywhere on your computer:

```powershell
# Windows
codigo ingest "C:\Users\you\projects\my-project"
```

```bash
# macOS / Linux
codigo ingest ~/projects/my-project
```

Output:

```text
Ingested config.py: 1 code chunks.
Ingested monitor.py: 11 code chunks.
Ingested tests/test_monitor.py: 7 code chunks.

New: 3, Modified: 0, Unchanged: 0, Deleted: 0
```

You can ingest as many projects as you like. To try Codigo right away, the repository includes a small sample project, [windows-linux-server-monitor](codebases/windows-linux-server-monitor):

```bash
codigo ingest codebases/windows-linux-server-monitor
codigo ask "What is the CPU threshold?"
```

Your own projects can live anywhere on your computer. Any other folder you create inside `codebases/` is ignored by git, so your code is never committed by accident. The `codebases/` folder is only a convenience: delete it if you don't want the sample, and Codigo works exactly the same.

### 2. Ask questions

One question:

```bash
codigo ask "What is the disk threshold?"
```

Or start an interactive session and ask as many as you like (type `exit` to quit):

```bash
codigo ask
```

Questions are matched against **everything you have ingested**, across all projects. The source list shows which project each result came from.

### 3. Keep it up to date

Run `codigo ingest` again whenever your code changes. Codigo compares a SHA-256 fingerprint of every file with what it stored last time:

| File status | What Codigo does |
| --- | --- |
| New | Reads, chunks, embeds and stores it |
| Unchanged | Skips it completely, so nothing is embedded again |
| Modified | Embeds the new version first, then replaces the old chunks |
| Deleted | Removes its chunks, so deleted code never appears in answers |
| Renamed or moved | Removes the old path and ingests the new one |

Only the latest version of each file is searchable.

## Writing good questions

Codigo answers from the code that was retrieved, so questions about **what your code does** work best:

- "What is the disk threshold?"
- "How do I get the number of CPU cores?"
- "What happens when RAM usage is above the threshold?"
- "What columns are in the CSV report?"
- "Is there a test for the disk threshold?"

It cannot answer questions about the database itself (for example, "which projects are ingested?") or about things that are not in your code. In both cases it replies that it couldn't find relevant code.

## Configuration

Settings are constants at the top of the source files. Edit them directly.

| Setting | File | Default | What it does |
| --- | --- | --- | --- |
| `GENERATION_MODEL` | `src/codigo/llm/assistant.py` | `qwen3.5:2b` | Model that writes answers |
| `EMBEDDING_MODEL` | `src/codigo/embeddings/embedder.py` and `src/codigo/retrieval/retriever.py` | `nomic-embed-text` | Model that creates embeddings. Change it in **both** files, then re-ingest |
| `MAX_DISTANCE` | `src/codigo/retrieval/retriever.py` | `0.85` | How close a chunk must be to count as relevant. Lower is stricter |
| `DEFAULT_N_RESULTS` | `src/codigo/retrieval/retriever.py` | `5` | How many chunks are retrieved per question |
| `SUPPORTED_EXTENSIONS` | `src/codigo/ingestion/file_reader.py` | `{".py"}` | File types that are ingested |
| `MAX_FILE_SIZE` | `src/codigo/ingestion/file_reader.py` | 1 MB | Larger files are skipped |
| `EXCLUDED_DIRS` | `src/codigo/ingestion/file_manager.py` | `.git`, `.venv`, `venv`, `__pycache__`, `node_modules` | Folders that are never scanned |
| `MAX_CLASS_LINES` | `src/codigo/ingestion/chunker.py` | `60` | Classes longer than this are split into one chunk per method |

**Using a bigger or different answer model:** download it with `ollama pull <name>`, then change `GENERATION_MODEL`. Larger models usually answer better but run slower and need more memory. The `qwen3.5` models support the `think` option, which the code turns off. If a model you choose doesn't support it, remove `think=False` from the `ollama.chat` call in `assistant.py`.

**Changing the embedding model:** a different embedding model produces different vectors, so delete the `storage/chroma` folder and ingest your projects again.

**Re-ingesting after changes:** Codigo skips files whose content has not changed. After changing the embedding model or the chunker, delete the `storage/chroma` folder and run `codigo ingest` again.

## Project structure

```text
codigo/
├── src/codigo/
│   ├── cli.py                  # codigo ingest / codigo ask
│   ├── ingestion/
│   │   ├── file_reader.py      # reads and validates source files
│   │   ├── file_manager.py     # scans folders, SHA-256 hashes, detects changes
│   │   ├── chunker.py          # splits code into chunks using Python's AST
│   │   └── pipeline.py         # runs the whole ingestion workflow
│   ├── embeddings/embedder.py  # creates vectors through Ollama
│   ├── storage/vector_db.py    # stores, replaces and deletes chunks in ChromaDB
│   ├── retrieval/retriever.py  # finds the closest chunks for a question
│   └── llm/assistant.py        # builds the prompt and generates the answer
├── tests/                      # automated tests
├── codebases/                  # a sample project to try; other projects here are git-ignored
├── storage/chroma/             # the local database (created automatically)
└── pyproject.toml
```

Each chunk is stored with its code, vector and metadata: name, type (`imports`, `module`, `function`, `class`, `method`), start and end line, project folder, relative file path, file hash and ingestion time.

## Limitations

- **Python only for now.** The chunker reads code with Python's AST, so only Python is understood. `SUPPORTED_EXTENSIONS` and `MAX_FILE_SIZE` in `src/codigo/ingestion/file_reader.py` can be adjusted, but adding another extension, such as `.js`, is not enough: the file would be skipped because it isn't valid Python. Supporting another language needs a new chunker.
- **Small local model:** answers can occasionally be incomplete or include paths copied from code comments. Always check the source list, which is always accurate.
- **Very large functions** are not split into smaller pieces.
- **Only the closest matches are searched.** Codigo reads the 5 chunks closest to your question, so a question that asks for everything of one kind, such as "what commands does it have?", can come back incomplete. Ask about a specific function or feature, or name it directly, such as `set_value`.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `Could not reach Ollama` | Start the Ollama app, then try again |
| `model "..." not found` | Download it with `ollama pull <model name>` |
| `codigo` is not recognized | Activate the virtual environment, then run `pip install -e .` again |
| "I couldn't find relevant code" | Run `codigo ingest <folder>` first, or ask about something that is in your code |
| Answers look out of date | Run `codigo ingest <folder>` again |
| Want to start over | Delete the `storage/chroma` folder, then run `codigo ingest` again |

## Development

```bash
pip install -e ".[dev]"
pytest
```

Run `pytest` from the repository root. It runs the tests in `tests/` only, which cover the file reader, the chunker, change detection and the retriever's name matching.

## License

Codigo is free to use, modify and share under the [MIT License](LICENSE).