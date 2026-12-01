import pytest

from ai.thinking import split_thinking


@pytest.mark.parametrize(
    "text, expected",
    [
        # Normal thinking reply.
        ("<think>plan it</think>\n\nThe answer.", ("plan it", "The answer.", False)),
        # Qwen3 in /no_think mode writes an empty block.
        ("<think>\n\n</think>\n\nJust the answer.", ("", "Just the answer.", False)),
        # Stopped mid-thought: no <think> leaking into the answer.
        ("<think>still going", ("still going", "", True)),
        # Template wrote <think> into the prompt; only the close tag appears.
        ("reasoning here</think>Answer", ("reasoning here", "Answer", False)),
        # A model that never thinks.
        ("Plain answer", ("", "Plain answer", False)),
        ("", ("", "", False)),
        # Finished replies keep a trailing "<" (no streaming trimming).
        ("Use a <", ("", "Use a <", False)),
    ],
)
def test_split_thinking(text, expected):
    assert split_thinking(text) == expected


def test_streaming_hides_half_received_tags():
    # The opening tag is arriving one piece at a time.
    assert split_thinking("<th", streaming=True) == ("", "", False)
    # The closing tag is half-way in.
    assert split_thinking("<think>idea</thi", streaming=True) == ("idea", "", True)
    # Answer text ending in something that looks like a tag start.
    assert split_thinking("2 <", streaming=True) == ("", "2", False)


def test_streaming_token_by_token_matches_final_result():
    full = "<think>Let me add 2 and 2.</think>\n\n**4**"
    tokens = ["<", "think", ">Let me", " add 2", " and 2.", "</", "think>", "\n\n**4**"]

    buffer = ""
    for token in tokens:
        buffer += token
        thinking, answer, _ = split_thinking(buffer, streaming=True)
        # Tag fragments never show up in either panel.
        assert "<" not in thinking
        assert "think>" not in answer

    assert split_thinking(buffer, streaming=True) == split_thinking(full)
    assert split_thinking(full) == ("Let me add 2 and 2.", "**4**", False)
