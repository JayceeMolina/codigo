import argparse
import sys

import ollama

from codigo.ingestion.pipeline import ingest_directory
from codigo.llm.assistant import generate_answer
from codigo.retrieval.retriever import retrieve_chunks


# Input:  args.directory = r"codebases\windows-linux-server-monitor"
#
# Output (printed): one "Indexed ..." line per file that needed embedding,
#                   then "New: 7, Modified: 0, Unchanged: 0, Deleted: 0"
def _run_ingest(args: argparse.Namespace) -> None:
    """Index a project folder."""

    changes = ingest_directory(args.directory)

    print(
        f"\nNew: {len(changes.new)}, Modified: {len(changes.modified)}, "
        f"Unchanged: {len(changes.unchanged)}, Deleted: {len(changes.deleted)}"
    )


# Input:  question = "What is the disk threshold?"
#
# Output (printed): the answer, then the source list built from ChromaDB metadata.
def _answer_question(question: str) -> None:
    """Retrieve matching code and print the generated answer."""

    # retrieved_chunks = [{"id": ..., "content": ..., "metadata": {...},
    #                      "distance": 0.62}, ...]  ([] if nothing is close enough)
    retrieved_chunks = retrieve_chunks(question)

    print(f"\n{generate_answer(question, retrieved_chunks)}\n")


# Input:  args.question = "What is the disk threshold?"   -> one answer
#         args.question = None                           -> prompt for questions
#                                                           until "exit" or Ctrl+C
def _run_ask(args: argparse.Namespace) -> None:
    """Answer one question, or keep asking when none is given."""

    if args.question:
        _answer_question(args.question)
        return

    print('Ask about your indexed code. Type "exit" to quit.')

    while True:
        try:
            question = input("\nQuestion: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return

        if question.lower() == "exit":
            return

        # An empty line just asks again; generate_answer() rejects empty questions.
        if question:
            _answer_question(question)


def _build_parser() -> argparse.ArgumentParser:
    """Define the commands: codigo ingest <directory>, codigo ask [question]."""

    parser = argparse.ArgumentParser(
        prog="codigo",
        description="Ask questions about your own Python code, locally.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    ingest = commands.add_parser("ingest", help="index a project folder")
    ingest.add_argument("directory", help="folder containing your .py files")
    ingest.set_defaults(run=_run_ingest)

    ask = commands.add_parser("ask", help="ask a question about indexed code")
    ask.add_argument(
        "question",
        nargs="?",
        help="your question in quotes; leave out to ask several in a row",
    )
    ask.set_defaults(run=_run_ask)

    return parser


# Usage: codigo ingest "C:\Users\USER\Upskill\codigo\codebases\my-project"
#        codigo ask "What is the disk threshold?"
#        codigo ask
#
# sys.argv = ["codigo", "ask", "What is the disk threshold?"]
# args     = Namespace(command="ask", question="What is the disk threshold?", ...)
def app() -> None:
    """Command-line entry point, registered as `codigo` in pyproject.toml."""

    args = _build_parser().parse_args()

    try:
        args.run(args)
    except ConnectionError:
        sys.exit("Could not reach Ollama. Start the Ollama app and try again.")
    except ollama.ResponseError as error:
        # 404 means a model has not been downloaded yet.
        if error.status_code == 404:
            sys.exit(f"{error}\nDownload the model first: ollama pull <model name>")
        sys.exit(f"Ollama error: {error}")
    except (OSError, ValueError) as error:
        # e.g. "Path is not a directory: ..."
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    app()
