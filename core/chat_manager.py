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

    def add_user_message(
        self,
        content: str
    ):

        if (
            self.current_chat_id
            is None
        ):

            return

        self.database.add_message(
            chat_id=(
                self.current_chat_id
            ),
            role="user",
            content=content
        )

    def add_assistant_message(
        self,
        content: str,
        thinking: str,
        input_tokens: int,
        thinking_tokens: int,
        answer_tokens: int,
        total_tokens: int,
        generation_time: float,
        tokens_per_second: float,
        chat_id: Optional[int] = None
    ):

        # Save to the chat the reply was started in, if given;
        # otherwise fall back to the current chat.
        if chat_id is None:

            chat_id = (
                self.current_chat_id
            )

        if chat_id is None:

            return

        self.database.add_message(
            chat_id=chat_id,
            role="assistant",
            content=content,
            thinking=thinking,
            input_tokens=input_tokens,
            thinking_tokens=thinking_tokens,
            answer_tokens=answer_tokens,
            total_tokens=total_tokens,
            generation_time=(
                generation_time
            ),
            tokens_per_second=(
                tokens_per_second
            )
        )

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