import os
import time
from pathlib import Path
from typing import Callable, Dict, Generator, List, Optional

from llama_cpp import Llama

from ai.thinking import split_thinking


def default_thread_count() -> int:
    """
    llama.cpp runs fastest with one thread per physical core.
    os.cpu_count() reports logical cores (usually 2 per physical
    core with hyper-threading), so use half of it.
    """

    return max(
        1,
        (os.cpu_count() or 4) // 2
    )


class LLMService:

    def __init__(
        self,
        model_path: str,
        n_ctx: int = 8192,
        n_threads: Optional[int] = None
    ):

        self.model_path = Path(
            model_path
        )

        self.n_ctx = n_ctx

        if n_threads is None:

            n_threads = default_thread_count()

        self.n_threads = n_threads

        self.llm: Optional[Llama] = None

        self.stop_requested = False

        self.conversation_history: List[
            Dict[str, str]
        ] = []

    def load_model(
        self,
        status_callback: Optional[
            Callable[[str], None]
        ] = None
    ):

        if not self.model_path.exists():

            raise FileNotFoundError(
                f"Model file not found:\n"
                f"{self.model_path}"
            )

        if status_callback:

            status_callback(
                f"● Loading {self.model_path.name}..."
            )

        self.llm = Llama(
            model_path=str(
                self.model_path
            ),
            n_ctx=self.n_ctx,
            n_threads=self.n_threads,
            verbose=False
        )

        self.clear_conversation()

        if status_callback:

            status_callback(
                "● Model Ready"
            )

    def is_loaded(
        self
    ) -> bool:

        return self.llm is not None

    def stop_generation(
        self
    ):

        self.stop_requested = True

    def clear_conversation(
        self
    ):

        self.conversation_history = []

    def count_tokens(
        self,
        text: str
    ) -> int:

        if self.llm is None:

            return 0

        if not text:

            return 0

        tokens = self.llm.tokenize(
            text.encode(
                "utf-8"
            ),
            add_bos=False
        )

        return len(
            tokens
        )

    SYSTEM_PROMPT = (
        "You are a helpful local AI assistant. "
        "Answer accurately and clearly. "
        "Use Markdown formatting including headings, "
        "bold text, bullet points, numbered lists, "
        "and tables when useful. "
        "Use relevant emojis naturally. "
        "Do not overuse emojis."
    )

    # Sampling settings recommended by the Qwen3 model card for
    # each mode. min_p defaults to 0.05 in llama.cpp; Qwen says 0.
    THINKING_SAMPLING = {
        "temperature": 0.6,
        "top_p": 0.95,
        "top_k": 20,
        "min_p": 0.0
    }

    NORMAL_SAMPLING = {
        "temperature": 0.7,
        "top_p": 0.8,
        "top_k": 20,
        "min_p": 0.0
    }

    # Approximate tokens the chat template adds around each
    # message (role markers, start/end tokens).
    MESSAGE_OVERHEAD_TOKENS = 8

    # Extra room for the assistant prefix and estimation error.
    SAFETY_MARGIN_TOKENS = 64

    # Smallest reply we are willing to allow.
    MIN_REPLY_TOKENS = 256

    def message_tokens(
        self,
        message: Dict[str, str]
    ) -> int:

        return (
            self.count_tokens(
                message["content"]
            )
            + self.MESSAGE_OVERHEAD_TOKENS
        )

    def fit_history_to_context(
        self,
        fixed_messages: List[Dict[str, str]],
        max_tokens: int
    ):
        """
        Remove the oldest messages from conversation_history
        until the prompt leaves room for a reply.

        Returns (prompt_tokens, reply_tokens): the estimated
        prompt size and the max_tokens value to request.
        """

        usable_context = (
            self.n_ctx
            - self.SAFETY_MARGIN_TOKENS
        )

        fixed_tokens = sum(
            self.message_tokens(message)
            for message in fixed_messages
        )

        if (
            fixed_tokens + self.MIN_REPLY_TOKENS
            > usable_context
        ):

            raise ValueError(
                "Your message is too long for the model's "
                f"context window ({self.n_ctx} tokens). "
                "Please shorten it and try again."
            )

        # Keep at least this much room for the reply, but
        # don't reserve so much that all history is lost.
        reply_reserve = max(
            self.MIN_REPLY_TOKENS,
            min(
                max_tokens,
                self.n_ctx // 4
            )
        )

        history_budget = max(
            0,
            usable_context
            - fixed_tokens
            - reply_reserve
        )

        history_tokens = [
            self.message_tokens(message)
            for message in self.conversation_history
        ]

        # Drop the oldest messages first. Messages normally
        # come in user/assistant pairs, so drop two at a time
        # to keep the conversation starting with a user turn.
        while (
            self.conversation_history
            and sum(history_tokens) > history_budget
        ):

            drop = min(
                2,
                len(self.conversation_history)
            )

            del self.conversation_history[:drop]

            del history_tokens[:drop]

        prompt_tokens = (
            fixed_tokens
            + sum(history_tokens)
        )

        reply_tokens = min(
            max_tokens,
            usable_context - prompt_tokens
        )

        return (
            prompt_tokens,
            reply_tokens
        )

    def generate_stream(
        self,
        user_message: str,
        thinking_mode: bool = False,
        max_tokens: int = 4096,
        temperature: Optional[float] = None
    ) -> Generator:
        """
        Stream a reply to `user_message`.

        Yields ("raw", text) for each piece of text as it arrives
        (still containing any <think> tags), then one
        ("complete", result) with the reasoning and answer split
        apart and the generation statistics.

        `temperature` overrides the mode's recommended value.
        """

        if self.llm is None:

            raise RuntimeError(
                "The model is not loaded."
            )

        user_message = (
            user_message.strip()
        )

        if not user_message:

            return

        self.stop_requested = False

        start_time = (
            time.perf_counter()
        )

        # The prompt says nothing about reasoning: Qwen3 decides
        # whether to think from the /think or /no_think switch
        # added to the user's message below.
        system_entry = {
            "role": "system",
            "content": self.SYSTEM_PROMPT
        }

        switch = (
            "/think"
            if thinking_mode
            else "/no_think"
        )

        # The switch goes only to the model. History keeps the
        # user's own words.
        user_entry = {
            "role": "user",
            "content": f"{user_message} {switch}"
        }

        sampling = dict(
            self.THINKING_SAMPLING
            if thinking_mode
            else self.NORMAL_SAMPLING
        )

        if temperature is not None:

            sampling["temperature"] = temperature

        # Drop the oldest history so the prompt plus the reply
        # fit inside the model's context window (n_ctx).
        input_tokens, reply_tokens = (
            self.fit_history_to_context(
                [system_entry, user_entry],
                max_tokens
            )
        )

        messages = (
            [system_entry]
            + self.conversation_history
            + [user_entry]
        )

        stream = (
            self.llm
            .create_chat_completion(
                messages=messages,
                max_tokens=reply_tokens,
                stream=True,
                **sampling
            )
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

            yield (
                "raw",
                token
            )

        thinking_text, answer_text, _ = (
            split_thinking(
                full_response
            )
        )

        thinking_tokens = (
            self.count_tokens(
                thinking_text
            )
        )

        answer_tokens = (
            self.count_tokens(
                answer_text
            )
        )

        total_tokens = (
            thinking_tokens
            + answer_tokens
        )

        elapsed_time = (
            time.perf_counter()
            - start_time
        )

        tokens_per_second = (
            total_tokens
            / elapsed_time
            if elapsed_time > 0
            else 0
        )

        if answer_text:

            self.conversation_history.append(
                {
                    "role": "user",
                    "content": user_message
                }
            )

            self.conversation_history.append(
                {
                    "role": "assistant",
                    "content": answer_text
                }
            )

        yield (
            "complete",
            {
                "thinking": thinking_text,
                "answer": answer_text,
                "input_tokens": input_tokens,
                "thinking_tokens": thinking_tokens,
                "answer_tokens": answer_tokens,
                "total_tokens": total_tokens,
                "time": elapsed_time,
                "tokens_per_second": tokens_per_second,
                "stopped": self.stop_requested
            }
        )