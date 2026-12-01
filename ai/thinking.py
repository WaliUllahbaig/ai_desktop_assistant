"""
Split a model reply into its reasoning ("thinking") and its answer.

Qwen3 writes its reasoning inside <think>...</think> before the
answer. In no-think mode it still writes an empty <think></think>
block. This module is used both while a reply is streaming (so the
text may stop half-way through a tag) and on the finished reply.
"""

from typing import Tuple

OPEN_TAG = "<think>"
CLOSE_TAG = "</think>"


def _strip_partial_tag(text: str, tag: str) -> str:
    """
    Remove the start of `tag` if `text` ends with it, e.g. "abc</thi"
    becomes "abc". While streaming, a tag can arrive split across
    several tokens; this stops the fragment flashing on screen.
    """

    for length in range(len(tag) - 1, 0, -1):
        if text.endswith(tag[:length]):
            return text[:-length]
    return text


def split_thinking(
    text: str, streaming: bool = False
) -> Tuple[str, str, bool]:
    """
    Return (thinking, answer, still_thinking).

    still_thinking is True when <think> has been opened but not yet
    closed: the reply is still in its reasoning phase, or it was
    stopped there.

    With streaming=True, a half-received tag at the end of the text
    is hidden. Leave it False for a finished reply so no real text
    is ever dropped.
    """

    open_index = text.find(OPEN_TAG)

    if open_index != -1:
        before = text[:open_index]
        rest = text[open_index + len(OPEN_TAG):]
        close_index = rest.find(CLOSE_TAG)

        if close_index == -1:
            # Reasoning has started but not finished.
            thinking = rest
            if streaming:
                thinking = _strip_partial_tag(thinking, CLOSE_TAG)
            return thinking.strip(), before.strip(), True

        thinking = rest[:close_index]
        answer = before + rest[close_index + len(CLOSE_TAG):]
        return thinking.strip(), answer.strip(), False

    close_index = text.find(CLOSE_TAG)

    if close_index != -1:
        # Some chat templates write <think> into the prompt, so the
        # reply only contains the closing tag.
        thinking = text[:close_index]
        answer = text[close_index + len(CLOSE_TAG):]
        return thinking.strip(), answer.strip(), False

    if streaming:
        stripped = text.lstrip()

        if stripped and OPEN_TAG.startswith(stripped):
            # The reply so far is the start of "<think>"; wait.
            return "", "", False

        text = _strip_partial_tag(text, OPEN_TAG)

    return "", text.strip(), False
