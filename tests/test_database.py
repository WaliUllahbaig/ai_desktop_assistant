def count_rows(database, table):
    return database.connection.execute(
        f"SELECT COUNT(*) FROM {table}"
    ).fetchone()[0]


def test_create_chat_and_add_messages(database):
    chat_id = database.create_chat("First chat")
    database.add_message(chat_id, "user", "Hi")
    database.add_message(
        chat_id, "assistant", "Hello!", thinking="greet back", answer_tokens=1
    )

    messages = database.get_messages(chat_id)

    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert messages[1]["content"] == "Hello!"
    assert messages[1]["thinking"] == "greet back"
    assert messages[1]["answer_tokens"] == 1


def test_chats_created_in_same_second_newest_first(database):
    # CURRENT_TIMESTAMP has one-second resolution, so these share
    # the same updated_at; the id tie-breaker must order them.
    first = database.create_chat("first")
    second = database.create_chat("second")
    third = database.create_chat("third")

    assert [c["id"] for c in database.get_chats()] == [third, second, first]


def test_recently_updated_chat_comes_first(database):
    old = database.create_chat("old")
    new = database.create_chat("new")
    database.connection.execute(
        "UPDATE chats SET updated_at = '2020-01-01 00:00:00'"
    )

    # Adding a message bumps updated_at for the old chat only.
    database.add_message(old, "user", "back again")

    assert [c["id"] for c in database.get_chats()] == [old, new]


def test_foreign_keys_enabled(database):
    enabled = database.connection.execute("PRAGMA foreign_keys").fetchone()[0]
    assert enabled == 1


def test_delete_chat_cascades_to_messages(database):
    keep = database.create_chat("keep")
    remove = database.create_chat("remove")
    database.add_message(keep, "user", "a")
    database.add_message(remove, "user", "b")
    database.add_message(remove, "assistant", "c")

    database.delete_chat(remove)

    assert [c["id"] for c in database.get_chats()] == [keep]
    assert database.get_messages(remove) == []
    assert count_rows(database, "messages") == 1


def test_clear_all_chats_empties_both_tables(database):
    chat_id = database.create_chat("x")
    database.add_message(chat_id, "user", "y")

    database.clear_all_chats()

    assert count_rows(database, "chats") == 0
    assert count_rows(database, "messages") == 0


def test_add_exchange_creates_chat_and_saves_pair(database):
    chat_id = database.add_exchange(
        None, "My title", "Q?", "A!", thinking="t", answer_tokens=1
    )

    assert database.get_chats()[0]["title"] == "My title"
    messages = database.get_messages(chat_id)
    assert [(m["role"], m["content"]) for m in messages] == [
        ("user", "Q?"),
        ("assistant", "A!"),
    ]
    assert messages[1]["thinking"] == "t"


def test_add_exchange_failure_writes_nothing(database):
    import sqlite3

    import pytest

    # Chat 999 doesn't exist, so the foreign key check fails on the
    # first insert; the transaction must leave no partial rows.
    with pytest.raises(sqlite3.IntegrityError):
        database.add_exchange(999, "x", "Q?", "A!")

    assert count_rows(database, "messages") == 0

    with pytest.raises(TypeError):
        database.add_exchange(None, "x", "Q?", "A!", bogus=1)

    assert count_rows(database, "chats") == 0
