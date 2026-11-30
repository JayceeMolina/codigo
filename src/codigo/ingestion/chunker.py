import ast
from dataclasses import dataclass

# Classes longer than this are split into one chunk per method.
MAX_CLASS_LINES = 60

# Maximum number of variable names used to label a module chunk.
MAX_NAMES = 5


@dataclass
class CodeChunk:
    """Represents a logical section of source code."""

    name: str
    chunk_type: str
    start_line: int
    end_line: int
    content: str


@dataclass
class _Block:
    """A line range and the statements inside it, before becoming a chunk."""

    chunk_type: str
    nodes: list[ast.stmt]
    start_line: int
    end_line: int


# Input:  "    return value"
# Output: 4 (number of leading spaces)
def _indent(line: str) -> int:
    """Return how far a line is indented."""

    return len(line) - len(line.lstrip())


# Input:
#     node         = AST node of "DURATION = 20"
#     lines        = [..., "# Simulation settings", "DURATION = 20", ...]
#     previous_end = 5  (last line used by the statement before this one)
#
# Output: 8 (line where this statement's block begins)
def _find_start_line(node: ast.stmt, lines: list[str], previous_end: int) -> int:
    """Return a statement's first line, including decorators and comments."""

    # node.lineno points at "def" or "class", so decorators above it are checked.
    # "@dataclass"       <- line 4  (start_line)
    # "class CodeChunk:" <- line 5  (node.lineno)
    decorators = getattr(node, "decorator_list", [])
    start_line = min([node.lineno] + [item.lineno for item in decorators])

    # Walk upward over comments and blank lines. start_line moves only to
    # comment lines, so blank lines at the top are never included.
    # "# Simulation settings" <- line 8  (new start_line)
    # ""                      <- line 9
    # "DURATION = 20"         <- line 10 (node.lineno)
    line_number = start_line - 1
    while line_number > previous_end:
        # lines[line_number - 1] because list positions start at 0.
        line = lines[line_number - 1]

        if line.strip().startswith("#") and _indent(line) <= node.col_offset:
            start_line = line_number
        elif line.strip():
            break

        line_number -= 1

    return start_line


# Input:  node = AST node of "def f():", whose last statement is on line 2
#         lines = ["def f():", "    pass", "    # end of f", "", "x = 1"]
#
# Output: 3 (the indented comment still belongs to f)
def _find_end_line(node: ast.stmt, lines: list[str]) -> int:
    """Return a statement's last line, including indented comments below it."""

    end_line = node.end_lineno

    # lines[end_line:] starts at the line right after the statement.
    for line_number, line in enumerate(lines[end_line:], start=end_line + 1):
        if not line.strip():
            continue

        if not line.strip().startswith("#") or _indent(line) <= node.col_offset:
            break

        end_line = line_number

    return end_line


# Input:  AST node of "import csv"          -> Output: "imports"
#         AST node of "def save_report()"   -> Output: "function"
#         AST node of "CPU_THRESHOLD = 80"  -> Output: "module"
def _statement_type(node: ast.stmt) -> str:
    """Return the chunk type of one statement."""

    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return "function"
    if isinstance(node, ast.ClassDef):
        return "class"
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return "imports"
    return "module"


# Input:  nodes = [Import, Import, Assign, FunctionDef], previous_end = 0
#
# Output: [
#     _Block("imports", [Import, Import], start_line=1, end_line=2),
#     _Block("module", [Assign], start_line=4, end_line=4),
#     _Block("function", [FunctionDef], start_line=7, end_line=9),
# ]
def _group_statements(
    nodes: list[ast.stmt],
    lines: list[str],
    previous_end: int,
) -> list[_Block]:
    """Group neighbouring imports and module statements into blocks."""

    blocks = []

    for node in nodes:
        chunk_type = _statement_type(node)
        start_line = _find_start_line(node, lines, previous_end)
        end_line = _find_end_line(node, lines)

        # Join the previous block when both are the same kind of module code,
        # or when two statements share a line: "x = 1; import os"
        same_group = blocks and (
            (
                chunk_type in ("imports", "module")
                and blocks[-1].chunk_type == chunk_type
            )
            or start_line <= previous_end
        )

        if same_group:
            blocks[-1].nodes.append(node)
            blocks[-1].end_line = max(blocks[-1].end_line, end_line)
        else:
            blocks.append(_Block(chunk_type, [node], start_line, end_line))

        previous_end = max(previous_end, end_line)

    return blocks


# Input:  nodes = [Assign "CPU_THRESHOLD", Assign "RAM_THRESHOLD"]
#
# Output: "CPU_THRESHOLD, RAM_THRESHOLD"
#         "module_code" when the statements assign no variables
def _module_name(nodes: list[ast.stmt]) -> str:
    """Label module code using the variables it assigns."""

    names = []

    for node in nodes:
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        else:
            continue

        names.extend(item.id for item in targets if isinstance(item, ast.Name))

    # dict.fromkeys() removes repeated names and keeps their order.
    names = list(dict.fromkeys(names))

    if not names:
        return "module_code"

    label = ", ".join(names[:MAX_NAMES])
    return f"{label}, ..." if len(names) > MAX_NAMES else label


# Input:
#     lines      = ["CPU_THRESHOLD = 80", "RAM_THRESHOLD = 80", ...]
#     name       = "CPU_THRESHOLD, RAM_THRESHOLD", chunk_type = "module"
#     start_line = 1, end_line = 2
#
# Output: CodeChunk(name="CPU_THRESHOLD, RAM_THRESHOLD", chunk_type="module",
#                   start_line=1, end_line=2, content="CPU_THRESHOLD = 80\n...")
def _build_chunk(
    lines: list[str],
    name: str,
    chunk_type: str,
    start_line: int,
    end_line: int,
) -> CodeChunk:
    """Create a chunk from a range of source lines."""

    # Lines 1-3 are list positions 0, 1, 2 -> lines[0:3]
    content = "\n".join(lines[start_line - 1 : end_line])

    return CodeChunk(
        name=name,
        chunk_type=chunk_type,
        start_line=start_line,
        end_line=end_line,
        content=content,
    )


# Input:  a _Block holding "class Monitor:" (lines 10-120)
#
# Output: [
#     CodeChunk(name="Monitor", chunk_type="class", start_line=10, ...),
#     CodeChunk(name="Monitor.check_cpu", chunk_type="method", start_line=14, ...),
#     CodeChunk(name="Monitor.check_ram", chunk_type="method", start_line=40, ...),
# ]
def _split_class(block: _Block, lines: list[str]) -> list[CodeChunk]:
    """Split a large class into its header and one chunk per method."""

    node = block.nodes[0]
    parts = _group_statements(node.body, lines, previous_end=node.lineno)
    chunks = []

    # The "class Monitor:" line must stay in the first chunk.
    if parts[0].chunk_type in ("imports", "module"):
        # A docstring or class variable follows, so extend it upward.
        parts[0].start_line = block.start_line
    else:
        # A method follows, so the lines above it become the header chunk.
        header_end = parts[0].start_line - 1

        while not lines[header_end - 1].strip():
            header_end -= 1

        chunks.append(
            _build_chunk(lines, node.name, "class", block.start_line, header_end)
        )

    for part in parts:
        first = part.nodes[0]

        if part.chunk_type == "function":
            name, chunk_type = f"{node.name}.{first.name}", "method"
        elif part.chunk_type == "class":
            name, chunk_type = f"{node.name}.{first.name}", "class"
        else:
            name, chunk_type = node.name, "class"

        chunks.append(
            _build_chunk(lines, name, chunk_type, part.start_line, part.end_line)
        )

    return chunks


# Input:  source_code = "import csv\n...\n\ndef save_report(...):\n    ..."
#
# Output: [
#     CodeChunk(name="imports", chunk_type="imports", start_line=1, end_line=4, ...),
#     CodeChunk(name="save_report", chunk_type="function", start_line=7, ...),
# ]
#
# Flow: parse -> group top-level statements into blocks
#       -> turn each block into one chunk (large classes into several)
def chunk_python_code(source_code: str) -> list[CodeChunk]:
    """Split Python source into imports, module code, functions, and classes."""
    try:
        # Analyzes Python source code and converts it into an Abstract Syntax Tree (AST).
        # Convert source code into a structured representation that Python can inspect.
        tree = ast.parse(source_code)
    except SyntaxError as error:
        raise ValueError(f"Invalid Python source code: {error}") from error

    # Split the source code into lines
    # split("\n") counts lines the same way the AST does.
    lines = source_code.split("\n")
    chunks = []

    # tree.body contains the top-level statements found in the source file (import statement, functions, classes, etc...).
    # logger.py: [Import, Import, Import, Assign, Assign, ..., If, Expr, Assign]
    for block in _group_statements(tree.body, lines, previous_end=0):
        first = block.nodes[0]
        line_count = block.end_line - block.start_line + 1

        if block.chunk_type == "class" and line_count > MAX_CLASS_LINES:
            chunks.extend(_split_class(block, lines))
            continue

        if block.chunk_type in ("function", "class"):
            name = first.name  # "save_report"
        elif block.chunk_type == "imports":
            name = "imports"
        else:
            name = _module_name(block.nodes)  # "CPU_THRESHOLD, RAM_THRESHOLD, ..."

        chunks.append(
            _build_chunk(
                lines, name, block.chunk_type, block.start_line, block.end_line
            )
        )

    return chunks
