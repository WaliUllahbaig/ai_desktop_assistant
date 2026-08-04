from pathlib import Path

from llama_cpp import Llama


MODEL_DIR = Path("models")


def main():
    print("=" * 60)
    print("AI Desktop Assistant - Model Test")
    print("=" * 60)

    print()
    print("Model:")
    print("Qwen3-8B-Q4_K_M")

    print()
    print("Loading model...")
    print("The first run will download approximately 5 GB.")
    print("Please be patient.")
    print()

    llm = Llama.from_pretrained(
        repo_id="Qwen/Qwen3-8B-GGUF",
        filename="Qwen3-8B-Q4_K_M.gguf",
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
                "Give clear, accurate, concise answers."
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
    print("QWEN3 RESPONSE")
    print("=" * 60)

    print()
    print(answer)

    print()
    print("=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()