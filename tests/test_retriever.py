from codigo.retrieval.retriever import _extract_names


def test_extract_code_names():
    # snake_case and CamelCase words are names; ordinary words are not
    assert _extract_names("What does load_dotenv do?") == ["load_dotenv"]
    assert _extract_names("How does DotEnv.get work?") == ["DotEnv"]


def test_extract_backticked_names():
    # Words inside backticks are names even when they look ordinary
    assert _extract_names("What does `run` do in the CLI?") == ["run"]


def test_ignore_ordinary_words():
    # "CPU" is all capitals and "What" only has one, so neither is a name
    assert _extract_names("What is the CPU threshold?") == []
    assert _extract_names("How do I get the number of CPU cores?") == []
