"""
Shared test fixtures.

FakeLlama stands in for llama_cpp.Llama so the app's logic can be
tested in milliseconds, without loading a multi-GB model.
"""

import os

# Run Qt without opening real windows. Must be set before Qt starts.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from ai.database import ChatDatabase
from ai.llm_service import LLMService


class FakeLlama:
    """
    Minimal stand-in for llama_cpp.Llama.

    - tokenize(): one token per whitespace-separated word.
    - create_chat_completion(stream=True): yields `self.chunks`
      as streaming deltas. Set `self.error` to make it raise.
    """

    def __init__(self, chunks=None):
        self.chunks = list(chunks or ["Hello", " there", "!"])
        self.error = None
        self.calls = []
        # Called before each chunk is yielded; tests use it to
        # simulate the user pressing Stop mid-stream.
        self.on_chunk = None

    def tokenize(self, text: bytes, add_bos: bool = False):
        return text.decode("utf-8").split()

    def create_chat_completion(self, messages, stream=False, **kwargs):
        self.calls.append({"messages": messages, **kwargs})

        if self.error is not None:
            raise self.error

        def generator():
            # The first chunk of a real stream carries only the role.
            yield {"choices": [{"delta": {"role": "assistant"}}]}
            for index, chunk in enumerate(self.chunks):
                if self.on_chunk is not None:
                    self.on_chunk(index)
                yield {"choices": [{"delta": {"content": chunk}}]}

        return generator()


@pytest.fixture
def fake_llama():
    return FakeLlama()


@pytest.fixture
def llm_service(fake_llama):
    """An LLMService that is 'loaded' with FakeLlama."""
    service = LLMService(model_path="fake-model.gguf", n_ctx=2048, n_threads=1)
    service.llm = fake_llama
    return service


@pytest.fixture
def database(tmp_path):
    db = ChatDatabase(str(tmp_path / "chat_history.db"))
    yield db
    db.close()


@pytest.fixture
def window(qtbot, llm_service, tmp_path):
    """A MainWindow wired to FakeLlama and a temp database."""
    from ui.main_window import MainWindow

    win = MainWindow(
        llm_service=llm_service,
        database_path=tmp_path / "window.db",
    )
    qtbot.addWidget(win)
    # The fake model counts as already loaded.
    win.model_loaded()
    yield win
    win.close()


def send_and_wait(qtbot, window, text, timeout=5000):
    """Type `text`, press Send, and wait for the worker thread to end."""
    window.user_input.setPlainText(text)
    window.send_message()
    qtbot.waitUntil(lambda: window.generation_thread is None, timeout=timeout)
