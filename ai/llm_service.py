from pathlib import Path
from typing import Callable, Dict, Generator, List, Optional

from llama_cpp import Llama


class LLMService:
    def __init__(
        self,
        model_path: str,
        n_ctx: int = 4096,
        n_threads: int = 10,
    ):
        self.model_path = Path(model_path)
        self.n_ctx = n_ctx
        self.n_threads = n_threads
        self.llm: Optional[Llama] = None
        self.stop_requested = False
        self.conversation_history: List[Dict[str, str]] = []

        self.clear_conversation()

    def load_model(
        self,
        status_callback: Optional[Callable[[str], None]] = None,
    ) -> None:
        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Model file not found:\n{self.model_path}"
            )

        if status_callback:
            status_callback(
                "Loading Qwen3 model..."
            )

        self.llm = Llama(
            model_path=str(self.model_path),
            n_ctx=self.n_ctx,
            n_threads=self.n_threads,
            verbose=False,
        )

        self.clear_conversation()

        if status_callback:
            status_callback(
                "Qwen3 model loaded successfully."
            )

    def is_loaded(self) -> bool:
        return self.llm is not None

    def clear_conversation(self) -> None:
        self.conversation_history = [
            {
                "role": "system",
                "content": (
                    "You are a helpful local AI assistant. "
                    "Answer questions accurately and clearly."
                ),
            }
        ]

    def stop_generation(self) -> None:
        self.stop_requested = True

    def generate_stream(
        self,
        user_message: str,
        thinking_mode: bool = False,
        max_tokens: int = 512,
        temperature: float = 0.7,
    ) -> Generator[str, None, None]:
        if self.llm is None:
            raise RuntimeError(
                "The model is not loaded. "
                "Please load the model first."
            )

        user_message = user_message.strip()

        if not user_message:
            return

        self.stop_requested = False

        if thinking_mode:
            system_message = (
                "You are a helpful local AI assistant. "
                "Think carefully about the user's question "
                "before providing the final answer. "
                "Provide a clear and accurate final response."
            )
        else:
            system_message = (
                "You are a helpful local AI assistant. "
                "Answer the user's question directly, "
                "clearly, and accurately."
            )

        messages = [
            {
                "role": "system",
                "content": system_message,
            }
        ]

        messages.extend(
            self.conversation_history[1:]
        )

        messages.append(
            {
                "role": "user",
                "content": user_message,
            }
        )

        stream = self.llm.create_chat_completion(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=0.9,
            stream=True,
        )

        full_response = ""

        for chunk in stream:
            if self.stop_requested:
                break

            choices = chunk.get(
                "choices",
                []
            )

            if not choices:
                continue

            delta = choices[0].get(
                "delta",
                {}
            )

            token = delta.get(
                "content"
            )

            if not token:
                continue

            full_response += token

            yield token

        if full_response:
            self.conversation_history.append(
                {
                    "role": "user",
                    "content": user_message,
                }
            )

            self.conversation_history.append(
                {
                    "role": "assistant",
                    "content": full_response,
                }
            )

    def get_conversation_history(
        self,
    ) -> List[Dict[str, str]]:
        return list(
            self.conversation_history
        )