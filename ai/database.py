import sqlite3
from pathlib import Path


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