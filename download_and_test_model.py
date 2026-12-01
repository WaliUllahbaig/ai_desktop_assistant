from pathlib import Path

from llama_cpp import Llama


MODEL_DIR = Path("models")

MODEL_NAME = "Qwen2.5-3B-Instruct-Q4_K_M"

REPO_ID = "Qwen/Qwen2.5-3B-Instruct-GGUF"

FILENAME = "qwen2.5-3b-instruct-q4_k_m.gguf"


def main():
    print("=" * 60)
    print("AI Desktop Assistant - Model Test")
    print("=" * 60)

    print()
    print("Model:")
    print(MODEL_NAME)

    print()
    print("Model repository:")
    print(REPO_ID)

    print()
    print("Loading model...")
    print("The model is approximately 2 GB.")
    print("The first run may take some time to download.")
    print()

    llm = Llama.from_pretrained(
        repo_id=REPO_ID,
        filename=FILENAME,
        local_dir=str(MODEL_DIR),
        n_ctx=4096,
        n_threads=10,
        verbose=True,
    )

    print()
    print("=" * 60)
    print("MODEL LOADED SUCCESSFULLY")
    print("=" * 60)

    messages = [
        {
            "role": "system",
            "content": (
                "You are a helpful local AI assistant. "
                "Give clear, accurate, concise answers. "
                "Explain technical concepts in a simple way."
            ),
        },
        {
            "role": "user",
            "content": (
                "Explain Python decorators to a data scientist "
                "who knows Python but has never used decorators."
            ),
        },
    ]

    print()
    print("Generating response...")
    print()

    response = llm.create_chat_completion(
        messages=messages,
        max_tokens=512,
        temperature=0.7,
        top_p=0.9,
    )

    answer = response["choices"][0]["message"]["content"]

    print("=" * 60)
    print("QWEN2.5-3B RESPONSE")
    print("=" * 60)

    print()
    print(answer)

    print()
    print("=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()
