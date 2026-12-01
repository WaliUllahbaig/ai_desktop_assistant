import sqlite3
from pathlib import Path
from typing import Optional


class ChatDatabase:

    def __init__(
        self,
        database_path: str
    ):

        self.database_path = Path(
            database_path
        )

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.connection = sqlite3.connect(
            str(
                self.database_path
            ),
            check_same_thread=False
        )

        self.connection.row_factory = (
            sqlite3.Row
        )

        # SQLite ignores FOREIGN KEY rules (including
        # ON DELETE CASCADE) unless this is switched on for
        # every new connection.
        self.connection.execute(
            "PRAGMA foreign_keys = ON"
        )

        self.create_tables()

    def create_tables(self):

        cursor = (
            self.connection.cursor()
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS chats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                thinking TEXT DEFAULT '',
                input_tokens INTEGER DEFAULT 0,
                thinking_tokens INTEGER DEFAULT 0,
                answer_tokens INTEGER DEFAULT 0,
                total_tokens INTEGER DEFAULT 0,
                generation_time REAL DEFAULT 0,
                tokens_per_second REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(chat_id)
                REFERENCES chats(id)
                ON DELETE CASCADE
            )
            """
        )

        self.connection.commit()

    def create_chat(
        self,
        title: str
    ) -> int:

        cursor = (
            self.connection.cursor()
        )

        cursor.execute(
            """
            INSERT INTO chats (
                title
            )
            VALUES (?)
            """,
            (
                title,
            )
        )

        self.connection.commit()

        return cursor.lastrowid

    def add_message(
        self,
        chat_id: int,
        role: str,
        content: str,
        thinking: str = "",
        input_tokens: int = 0,
        thinking_tokens: int = 0,
        answer_tokens: int = 0,
        total_tokens: int = 0,
        generation_time: float = 0,
        tokens_per_second: float = 0
    ):

        cursor = (
            self.connection.cursor()
        )

        cursor.execute(
            """
            INSERT INTO messages (
                chat_id,
                role,
                content,
                thinking,
                input_tokens,
                thinking_tokens,
                answer_tokens,
                total_tokens,
                generation_time,
                tokens_per_second
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                chat_id,
                role,
                content,
                thinking,
                input_tokens,
                thinking_tokens,
                answer_tokens,
                total_tokens,
                generation_time,
                tokens_per_second
            )
        )

        cursor.execute(
            """
            UPDATE chats
            SET updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                chat_id,
            )
        )

        self.connection.commit()

    def add_exchange(
        self,
        chat_id: Optional[int],
        title: str,
        question: str,
        answer: str,
        **assistant_fields
    ) -> int:
        """
        Save a question and its answer together, in one
        transaction: either both rows are written or neither is.
        If chat_id is None, a new chat called `title` is created
        in the same transaction. Returns the chat id.

        assistant_fields are the optional add_message() columns
        (thinking, input_tokens, ..., tokens_per_second).
        """

        allowed = {
            "thinking",
            "input_tokens",
            "thinking_tokens",
            "answer_tokens",
            "total_tokens",
            "generation_time",
            "tokens_per_second"
        }

        unknown = set(assistant_fields) - allowed

        if unknown:

            raise TypeError(
                f"Unknown message fields: {sorted(unknown)}"
            )

        columns = ["chat_id", "role", "content"] + list(
            assistant_fields
        )

        insert_assistant = (
            f"INSERT INTO messages ({', '.join(columns)}) "
            f"VALUES ({', '.join('?' * len(columns))})"
        )

        # `with connection` commits on success and rolls back
        # everything if any statement fails.
        with self.connection:

            if chat_id is None:

                chat_id = self.connection.execute(
                    "INSERT INTO chats (title) VALUES (?)",
                    (title,)
                ).lastrowid

            self.connection.execute(
                "INSERT INTO messages (chat_id, role, content) "
                "VALUES (?, 'user', ?)",
                (chat_id, question)
            )

            self.connection.execute(
                insert_assistant,
                [chat_id, "assistant", answer]
                + list(assistant_fields.values())
            )

            self.connection.execute(
                "UPDATE chats SET updated_at = CURRENT_TIMESTAMP "
                "WHERE id = ?",
                (chat_id,)
            )

        return chat_id

    def get_chats(self):

        cursor = (
            self.connection.cursor()
        )

        cursor.execute(
            """
            SELECT
                id,
                title,
                created_at,
                updated_at
            FROM chats
            ORDER BY updated_at DESC, id DESC
            """
        )

        return [
            dict(row)
            for row in cursor.fetchall()
        ]

    def get_messages(
        self,
        chat_id: int
    ):

        cursor = (
            self.connection.cursor()
        )

        cursor.execute(
            """
            SELECT
                id,
                role,
                content,
                thinking,
                input_tokens,
                thinking_tokens,
                answer_tokens,
                total_tokens,
                generation_time,
                tokens_per_second,
                created_at
            FROM messages
            WHERE chat_id = ?
            ORDER BY id ASC
            """,
            (
                chat_id,
            )
        )

        return [
            dict(row)
            for row in cursor.fetchall()
        ]

    def delete_chat(
        self,
        chat_id: int
    ):

        cursor = (
            self.connection.cursor()
        )

        # The chat's messages are removed automatically by
        # ON DELETE CASCADE.
        cursor.execute(
            """
            DELETE FROM chats
            WHERE id = ?
            """,
            (
                chat_id,
            )
        )

        self.connection.commit()

    def clear_all_chats(self):

        cursor = (
            self.connection.cursor()
        )

        cursor.execute(
            """
            DELETE FROM messages
            """
        )

        cursor.execute(
            """
            DELETE FROM chats
            """
        )

        self.connection.commit()

    def close(self):

        self.connection.close()