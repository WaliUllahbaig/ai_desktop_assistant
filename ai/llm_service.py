from pathlib import Path
from typing import Callable, Dict, Generator, List, Optional

from llama_cpp import Llama


class LLMService:
    """
    Handles the local Qwen3 GGUF language model.

    Responsibilities:
    - Load the GGUF model
    - Check model status
    - Manage conversation history
    - Generate streaming responses
    - Support normal and thinking modes
    - Request generation stop
    """

    def __init__(
        self,
        model_path: str,
        n_ctx: int = 4096,
        n_threads: int = 10,
    ):
        """
        Initialize the LLM service.

        Args:
            model_path: Path to the GGUF model file.
            n_ctx: Context window size.
            n_threads: Number of CPU threads.
        """

        self.model_path = Path(model_path)

        self.n_ctx = n_ctx

        self.n_threads = n_threads

        self.llm: Optional[Llama] = None

        self.stop_requested = False

        self.conversation_history: List[Dict[str, str]] = []

        self.clear_conversation()

    # ============================================================
    # MODEL LOADING
    # ============================================================

    def load_model(
        self,
        status_callback: Optional[Callable[[str], None]] = None,
    ) -> None:
        """
        Load the GGUF model into memory.

        Args:
            status_callback:
                Optional callback used to update the GUI status.
        """

        # Check if model file exists

        if not self.model_path.exists():
            raise FileNotFoundError(
                "GGUF model file was not found.\n\n"
                f"Expected model path:\n"
                f"{self.model_path}"
            )

        # Notify GUI

        if status_callback:
            status_callback(
                "Loading Qwen3 model into memory..."
            )

        # Load model

        self.llm = Llama(
            model_path=str(self.model_path),
            n_ctx=self.n_ctx,
            n_threads=self.n_threads,
            verbose=False,
        )

        # Reset conversation

        self.clear_conversation()

        # Notify GUI

        if status_callback:
            status_callback(
                "Qwen3 model loaded successfully."
            )

    # ============================================================
    # MODEL STATUS
    # ============================================================

    def is_loaded(self) -> bool:
        """
        Check whether the model is currently loaded.

        Returns:
            True if model is loaded.
            False otherwise.
        """

        return self.llm is not None

    # ============================================================
    # CLEAR CONVERSATION
    # ============================================================

    def clear_conversation(self) -> None:
        """
        Clear the conversation history.

        A system message is kept at the beginning.
        """

        self.conversation_history = [
            {
                "role": "system",
                "content": (
                    "You are a helpful local AI assistant. "
                    "Answer the user's questions accurately "
                    "and clearly. "
                    "Do not reveal private internal reasoning."
                ),
            }
        ]

    # ============================================================
    # STOP GENERATION
    # ============================================================

    def stop_generation(self) -> None:
        """
        Request the current generation to stop.

        The generation loop checks this flag while
        streaming the response.
        """

        self.stop_requested = True

    # ============================================================
    # GENERATE STREAM
    # ============================================================

    def generate_stream(
        self,
        user_message: str,
        thinking_mode: bool = False,
        max_tokens: int = 512,
        temperature: float = 0.7,
    ) -> Generator[str, None, None]:
        """
        Generate a response from the local Qwen3 model.

        Args:
            user_message:
                The user's question or message.

            thinking_mode:
                True:
                    Enable thinking mode.

                False:
                    Use normal response mode.

            max_tokens:
                Maximum number of tokens to generate.

            temperature:
                Controls randomness of the response.

        Yields:
            Individual response chunks for streaming.
        """

        # --------------------------------------------------------
        # Check whether model is loaded
        # --------------------------------------------------------

        if self.llm is None:
            raise RuntimeError(
                "The Qwen3 model is not loaded. "
                "Please load the model first."
            )

        # --------------------------------------------------------
        # Validate user message
        # --------------------------------------------------------

        user_message = user_message.strip()

        if not user_message:
            return

        # --------------------------------------------------------
        # Reset stop flag
        # --------------------------------------------------------

        self.stop_requested = False

        # --------------------------------------------------------
        # Add user message to conversation
        # --------------------------------------------------------

        self.conversation_history.append(
            {
                "role": "user",
                "content": user_message,
            }
        )

        # --------------------------------------------------------
        # Prepare Qwen3 thinking configuration
        # --------------------------------------------------------

        chat_template_kwargs = {
            "enable_thinking": thinking_mode
        }

        # --------------------------------------------------------
        # Generate streaming response
        # --------------------------------------------------------

        stream = self.llm.create_chat_completion(
            messages=self.conversation_history,
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=0.9,
            stream=True,
            chat_template_kwargs=chat_template_kwargs,
        )

        # --------------------------------------------------------
        # Store complete response
        # --------------------------------------------------------

        full_response = ""

        # --------------------------------------------------------
        # Process streaming chunks
        # --------------------------------------------------------

        for chunk in stream:

            # Check if user requested stop

            if self.stop_requested:
                break

            # Get choices

            choices = chunk.get(
                "choices",
                []
            )

            if not choices:
                continue

            # Get delta

            delta = choices[0].get(
                "delta",
                {}
            )

            # Get generated token

            token = delta.get(
                "content"
            )

            if not token:
                continue

            # Store token

            full_response += token

            # Send token to GUI

            yield token

        # --------------------------------------------------------
        # Save assistant response
        # --------------------------------------------------------

        if full_response:

            self.conversation_history.append(
                {
                    "role": "assistant",
                    "content": full_response,
                }
            )

    # ============================================================
    # GET CONVERSATION HISTORY
    # ============================================================

    def get_conversation_history(
        self,
    ) -> List[Dict[str, str]]:
        """
        Return the current conversation history.

        Returns:
            A copy of the conversation history.
        """

        return list(
            self.conversation_history
        )