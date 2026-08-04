from pathlib import Path
from typing import Callable, Dict, Generator, List, Optional, Tuple

from llama_cpp import Llama


class LLMService:
    def __init__(
        self,
        model_path: str,
        n_ctx: int = 8192,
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
        self.conversation_history = []

    def stop_generation(self) -> None:
        self.stop_requested = True

    def generate_stream(
        self,
        user_message: str,
        thinking_mode: bool = False,
        max_tokens: int = 2048,
        temperature: float = 0.7,
    ) -> Generator[Tuple[str, str], None, None]:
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
                "Think carefully and deeply about the user's question. "
                "Analyze the problem before giving the final answer. "
                "Your reasoning should be useful and relevant. "
                "After thinking, provide a clear, accurate, and complete "
                "final answer."
            )
        else:
            system_message = (
                "You are a helpful local AI assistant. "
                "Answer the user's question directly and accurately. "
                "Use concise reasoning to verify your answer before "
                "providing the final response."
            )

        messages = [
            {
                "role": "system",
                "content": system_message,
            }
        ]

        messages.extend(
            self.conversation_history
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
        buffer = ""
        thinking_started = False
        thinking_finished = False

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
            buffer += token

            while buffer:
                if not thinking_started:
                    think_start = buffer.find(
                        "<think>"
                    )

                    if think_start == -1:
                        if len(buffer) < 7:
                            break

                        answer_text = buffer[:-6]
                        buffer = buffer[-6:]

                        if answer_text:
                            thinking_finished = True
                            yield (
                                "answer",
                                answer_text
                            )

                        continue

                    before_think = buffer[:think_start]

                    if before_think:
                        yield (
                            "answer",
                            before_think
                        )

                    buffer = buffer[
                        think_start + len("<think>"):
                    ]

                    thinking_started = True
                    continue

                if not thinking_finished:
                    think_end = buffer.find(
                        "</think>"
                    )

                    if think_end == -1:
                        if len(buffer) <= 8:
                            break

                        thinking_text = buffer[:-7]
                        buffer = buffer[-7:]

                        if thinking_text:
                            yield (
                                "thinking",
                                thinking_text
                            )

                        continue

                    thinking_text = buffer[:think_end]

                    if thinking_text:
                        yield (
                            "thinking",
                            thinking_text
                        )

                    buffer = buffer[
                        think_end + len("</think>"):
                    ]

                    thinking_finished = True
                    continue

                if buffer:
                    yield (
                        "answer",
                        buffer
                    )

                    buffer = ""

        if buffer:
            if thinking_started and not thinking_finished:
                yield (
                    "thinking",
                    buffer
                )
            else:
                yield (
                    "answer",
                    buffer
                )

        final_answer = self._extract_final_answer(
            full_response
        )

        if final_answer:
            self.conversation_history.append(
                {
                    "role": "user",
                    "content": user_message,
                }
            )

            self.conversation_history.append(
                {
                    "role": "assistant",
                    "content": final_answer,
                }
            )

    def _extract_final_answer(
        self,
        response: str,
    ) -> str:
        if "<think>" in response:
            if "</think>" in response:
                return response.split(
                    "</think>",
                    1
                )[1].strip()

            return ""

        return response.strip()

    def get_conversation_history(
        self,
    ) -> List[Dict[str, str]]:
        return list(
            self.conversation_history
        )