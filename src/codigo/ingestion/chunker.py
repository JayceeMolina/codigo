import ast
from dataclasses import dataclass


@dataclass
class CodeChunk:
    """Represents a logical section of source code."""

    name: str
    chunk_type: str
    start_line: int
    end_line: int
    content: str


def chunk_python_code(source_code: str) -> list[CodeChunk]:
    """Extract top-level functions and classes from Python source code."""
    try:
        # Analyzes Python source code and converts it into an Abstract Syntax Tree (AST).
        # Convert source code into a structured representation that Python can inspect.
        tree = ast.parse(source_code)
    except SyntaxError as error:
        raise ValueError(f"Invalid Python source code: {error}") from error

    # Split the source code into lines
    lines = source_code.splitlines()
    chunks = []

    # tree.body contains the top-level statements found in the source file (import statement, functions, classes, etc...).
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            chunk_type = "function"
        elif isinstance(node, ast.ClassDef):
            chunk_type = "class"
        else:
            continue

        start_line = node.lineno
        end_line = node.end_lineno

        content = "\n".join(lines[start_line - 1 : end_line])

        chunks.append(
            CodeChunk(
                name=node.name,
                chunk_type=chunk_type,
                start_line=start_line,
                end_line=end_line,
                content=content,
            )
        )

    return chunks
