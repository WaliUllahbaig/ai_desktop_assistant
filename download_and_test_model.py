"""
Download the app's model into models/ (if it isn't there yet) and
check that it answers in both Normal and Thinking mode.

    python download_and_test_model.py
"""

import sys
from pathlib import Path

from huggingface_hub import hf_hub_download

from ai.llm_service import LLMService
from core.config import CONTEXT_SIZE, MODEL_FILENAME, MODEL_REPO

MODEL_DIR = Path(__file__).resolve().parent / "models"


def download_model() -> Path:
    model_path = MODEL_DIR / MODEL_FILENAME

    if model_path.exists():
        print(f"Model already downloaded: {model_path}")
        return model_path

    print(f"Downloading {MODEL_FILENAME} from {MODEL_REPO} ...")
    print("This is a few GB; the first run can take a while.")

    downloaded = hf_hub_download(
        repo_id=MODEL_REPO,
        filename=MODEL_FILENAME,
        local_dir=str(MODEL_DIR),
    )

    return Path(downloaded)


def ask(service: LLMService, question: str, thinking_mode: bool) -> dict:
    result = None
    for kind, data in service.generate_stream(
        question, thinking_mode=thinking_mode, max_tokens=1024
    ):
        if kind == "complete":
            result = data
    return result


def main():
    # Status lines and model replies contain symbols and emoji. When
    # output is redirected, Windows would print with cp1252 and crash
    # on them, so always print UTF-8 (replacing anything unprintable).
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    model_path = download_model()

    print()
    print("Loading model...")
    service = LLMService(str(model_path), n_ctx=CONTEXT_SIZE)
    service.load_model(status_callback=print)

    for thinking_mode in (False, True):
        service.clear_conversation()
        mode = "THINKING" if thinking_mode else "NORMAL"
        result = ask(service, "What is 17 * 23? Answer briefly.", thinking_mode)

        print()
        print("=" * 60)
        print(f"{mode} MODE")
        print("=" * 60)
        print(f"Thinking ({result['thinking_tokens']} tokens):")
        print(result["thinking"] or "(none)")
        print()
        print(f"Answer ({result['answer_tokens']} tokens):")
        print(result["answer"])
        print(f"Speed: {result['tokens_per_second']:.1f} tok/s")

    print()
    print("TEST COMPLETE")


if __name__ == "__main__":
    main()
