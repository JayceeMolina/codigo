import pytest

from codigo.ingestion.chunker import chunk_python_code


# Input:  chunks = [CodeChunk(name="imports", chunk_type="imports",
#                             start_line=1, end_line=2, content="..."), ...]
#
# Output: [("imports", "imports", 1, 2), ...]
def summarize(chunks):
    """Reduce chunks to the values the tests compare."""

    return [
        (chunk.name, chunk.chunk_type, chunk.start_line, chunk.end_line)
        for chunk in chunks
    ]


def test_split_imports_variables_and_functions():
    # Line 1-2: imports, line 4-5: variables, line 8-9: function
    source_code = (
        "import os\n"
        "import time\n"
        "\n"
        "CPU_THRESHOLD = 80\n"
        "RAM_THRESHOLD = 80\n"
        "\n"
        "\n"
        "def wait():\n"
        "    time.sleep(1)\n"
    )

    chunks = chunk_python_code(source_code)

    # Each tuple: (name, chunk_type, start_line, end_line)
    assert summarize(chunks) == [
        ("imports", "imports", 1, 2),
        ("CPU_THRESHOLD, RAM_THRESHOLD", "module", 4, 5),
        ("wait", "function", 8, 9),
    ]


def test_keep_comments_and_decorators():
    # Input: a comment and a decorator above the function
    source_code = (
        "# Return the cached value\n"
        "@cache\n"
        "def get_value():\n"
        "    return 1  # inline comment"
    )

    chunks = chunk_python_code(source_code)

    # Output: one chunk whose content is exactly the original code
    assert summarize(chunks) == [("get_value", "function", 1, 4)]
    assert chunks[0].content == source_code


def test_keep_small_class_whole():
    # A class of 60 lines or fewer stays in one chunk
    source_code = "class Monitor:\n    def check_cpu(self):\n        return True"

    chunks = chunk_python_code(source_code)

    assert summarize(chunks) == [("Monitor", "class", 1, 3)]


def test_split_large_class_into_methods():
    # method_body = "        total = 0\n        total = 0\n..." (30 lines)
    method_body = "        total = 0\n" * 30

    # 65 lines: class line, check_cpu (lines 2-32), blank, check_ram (34-64)
    source_code = (
        "class Monitor:\n"
        "    def check_cpu(self):\n"
        f"{method_body}"
        "\n"
        "    def check_ram(self):\n"
        f"{method_body}"
    )

    chunks = chunk_python_code(source_code)

    # Output: the class header, then one chunk per method
    assert summarize(chunks) == [
        ("Monitor", "class", 1, 1),
        ("Monitor.check_cpu", "method", 2, 32),
        ("Monitor.check_ram", "method", 34, 64),
    ]


def test_empty_file_has_no_chunks():
    # Input: ""   Output: []
    assert chunk_python_code("") == []


def test_reject_invalid_syntax():
    # Input: a function with a missing closing bracket
    with pytest.raises(ValueError, match="Invalid Python source code"):
        chunk_python_code("def broken(:\n    pass")
