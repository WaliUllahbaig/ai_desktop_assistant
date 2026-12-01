from typing import Optional

from ai.database import ChatDatabase


class ChatManager:

    def __init__(
        self,
        database: ChatDatabase
    ):

        self.database = database

        self.current_chat_id: Optional[
            int
        ] = None

    def create_chat(
        self,
        title: str
    ) -> int:

        chat_id = (
            self.database.create_chat(
                title
            )
        )

        self.current_chat_id = (
            chat_id
        )

        return chat_id

    def select_chat(
        self,
        chat_id: int
    ):

        self.current_chat_id = (
            chat_id
        )

    TITLE_LENGTH = 50

    def add_exchange(
        self,
        question: str,
        result: dict,
        chat_id: Optional[int] = None
    ) -> int:
        """
        Save a finished question/answer pair. `result` is the
        "complete" dict from LLMService.generate_stream().

        Saves to `chat_id`, or to a new chat titled with the
        start of the question if chat_id is None. The saved chat
        becomes the current chat. Returns its id.
        """

        chat_id = self.database.add_exchange(
            chat_id=chat_id,
            title=question[:self.TITLE_LENGTH],
            question=question,
            answer=result["answer"],
            thinking=result["thinking"],
            input_tokens=result["input_tokens"],
            thinking_tokens=result["thinking_tokens"],
            answer_tokens=result["answer_tokens"],
            total_tokens=result["total_tokens"],
            generation_time=result["time"],
            tokens_per_second=result["tokens_per_second"]
        )

        self.current_chat_id = chat_id

        return chat_id

    def get_chats(self):

        return (
            self.database
            .get_chats()
        )

    def get_messages(
        self,
        chat_id: int
    ):

        return (
            self.database
            .get_messages(
                chat_id
            )
        )

    def delete_chat(
        self,
        chat_id: int
    ):

        self.database.delete_chat(
            chat_id
        )

        if (
            self.current_chat_id
            == chat_id
        ):

            self.current_chat_id = None

    def clear_all_chats(self):

        self.database.clear_all_chats()

        self.current_chat_id = None