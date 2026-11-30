from __future__ import annotations


def test_declared_agent_stack_imports() -> None:
    import langfuse
    import langgraph
    from google import genai

    assert langgraph.__name__ == "langgraph"
    assert langfuse.__name__ == "langfuse"
    assert genai is not None
