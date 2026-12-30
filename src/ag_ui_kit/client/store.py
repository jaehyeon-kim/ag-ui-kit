"""Keeps conversations, each user's apart from the others': what a store does, and one that
writes a SQLite file."""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import time
import unicodedata
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, Protocol

from ag_ui_kit.client.errors import StoreError
from ag_ui_kit.config import (
    MAX_SEARCH_WORDS,
    MAX_TITLE_LENGTH,
    STORE_CLEANING,
    STORE_TIMEOUT,
)

# Each entry brings a file from the version before it to the next one. An entry is never
# changed after its release, so that a file of any older version can be opened.
_VERSIONS = (
    """
    CREATE TABLE conversation (
        user TEXT NOT NULL,
        id TEXT NOT NULL,
        agent TEXT NOT NULL,
        title TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        revision INTEGER NOT NULL,
        content TEXT NOT NULL,
        PRIMARY KEY (user, id)
    );
    CREATE INDEX conversation_by_time ON conversation (user, updated_at);
    """,
    """
    ALTER TABLE conversation ADD COLUMN text TEXT NOT NULL DEFAULT '';
    ALTER TABLE conversation ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE conversation ADD COLUMN status TEXT NOT NULL DEFAULT 'idle';
    """,
)
_WITH_TEXT = 2
"""The version whose new columns are filled from what the file holds already."""
_COLUMNS = "id, title, agent, created_at, updated_at, pinned, status"


@dataclass(frozen=True, kw_only=True)
class Conversation:
    """One entry in the list of a user's conversations."""

    id: str
    """The AG-UI thread of the conversation."""
    title: str
    """The start of the first message, or what the user renamed it to. It is plain text."""
    agent: str = ""
    """The name of the agent, empty in a chat with one agent."""
    created_at: datetime
    updated_at: datetime
    status: Literal["idle", "running", "waiting"] = "idle"
    """`running` while the agent works on it, and `waiting` when it asked something. A store
    keeps only `idle` and `waiting`."""
    pinned: bool = False
    """Whether the user keeps it at the top of the list."""


class Store(Protocol):
    """What a chat needs from the place that keeps its conversations.

    `ConversationStore` keeps them in a SQLite file. A class of the application with these
    methods can keep them elsewhere, such as in the database that it has already. The chat
    calls each method in a thread, and two of them can run at the same time. A method that
    fails raises a `StoreError`, whose text the user sees.

    Every method takes the user, and none may return or change what belongs to another one.
    """

    def list_conversations(
        self, user: str = "", *, limit: int | None = None, search: str = ""
    ) -> list[Conversation]:
        """List the conversations of a user: the pinned ones, then the latest change first.

        Args:
            user: The user.
            limit: How many to return at most. None returns all.
            search: Words that the title or the text has to hold, each in either of them and
                without regard to capital letters. An empty text finds all.

        Returns:
            The conversations, without their messages.
        """
        ...

    def find(self, user: str, conversation_id: str) -> Conversation:
        """Return the entry of one conversation.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.

        Returns:
            The entry, as `list_conversations` has it.

        Raises:
            StoreError: The user has no such conversation.
        """
        ...

    def load(
        self, user: str, conversation_id: str, *, after: int = 0
    ) -> tuple[int, str] | None:
        """Read what a conversation holds.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.
            after: The revision the caller has.

        Returns:
            The revision and the content, or None when the caller has the latest one.

        Raises:
            StoreError: The user has no such conversation.
        """
        ...

    def save(
        self,
        user: str,
        conversation_id: str,
        content: str,
        *,
        revision: int,
        title: str = "",
        agent: str = "",
        text: str = "",
        status: Literal["idle", "waiting"] = "idle",
    ) -> bool:
        """Write what a conversation holds, unless somebody else changed it.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.
            content: What to keep. It is JSON, and only the chat reads it.
            revision: The revision the content was made from, 0 for a new conversation.
            title: The title of a new conversation. A later save leaves the title as it is.
            agent: The name of the agent.
            text: The words of the messages, for the search.
            status: Whether the agent waits for an answer.

        Returns:
            Whether it was written. The store then holds the next revision, and 1 for a new
            conversation. False when it holds another revision, or the conversation was
            deleted. The check and the write have to be one step.
        """
        ...

    def rename(self, user: str, conversation_id: str, title: str) -> None:
        """Give a conversation another title.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.
            title: The new title.

        Raises:
            StoreError: The user has no such conversation.
            ValueError: The title is empty.
        """
        ...

    def pin(self, user: str, conversation_id: str, pinned: bool = True) -> None:
        """Keep a conversation at the top of the list, or let go of it.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.
            pinned: Whether it is at the top from now on.

        Raises:
            StoreError: The user has no such conversation.
        """
        ...

    def delete(self, user: str, conversation_id: str) -> None:
        """Delete a conversation. One that is gone already is no error.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.
        """
        ...


_log = logging.getLogger("ag_ui_kit.client")

_held: dict[tuple[int, str, str], object] = {}
"""The conversations that a session of this program changes now, by store, user and id."""


def hold(store: Store, user: str, conversation_id: str, holder: object) -> bool:
    """Keep a conversation for one session of this program, until `release`.

    Args:
        store: Where it is kept.
        user: The user it belongs to.
        conversation_id: The conversation.
        holder: The session, which holds the store too.

    Returns:
        False when another session holds it.
    """
    return _held.setdefault((id(store), user, conversation_id), holder) is holder


def is_held(
    store: Store, user: str, conversation_id: str, *, but: object = None
) -> bool:
    """Tell whether a session of this program works on a conversation now.

    Args:
        store: Where it is kept.
        user: The user it belongs to.
        conversation_id: The conversation.
        but: A session that does not count.

    Returns:
        True between `hold` and `release`.
    """
    return _held.get((id(store), user, conversation_id), but) is not but


def release(holder: object) -> None:
    """Let go of what a session holds.

    Args:
        holder: The session.
    """
    for key in [key for key, other in _held.items() if other is holder]:
        del _held[key]


class ConversationStore(Store):
    """The conversations of a chat in a SQLite file.

    Every method takes the user, and none returns or changes what belongs to another one.

    Example:
        ```python
        store = ConversationStore("chats.db")
        web.run("http://127.0.0.1:8000/", conversations=store)
        ```
    """

    def __init__(self, path: str | Path, *, keep_days: float | None = None) -> None:
        """Open the file, or create it so that only its owner can read it.

        On Windows, a new file has the access rights of its folder.

        Args:
            path: The file. Its folder has to exist. A file of an older version is brought
                up to date, and that version cannot open it any more.
            keep_days: After how many days without a change a conversation is deleted, for
                every user and also when it is pinned. Without it, none is.

        Raises:
            StoreError: The file cannot be opened, is not a file of ag-ui-kit, or was
                written by a newer version.
            ValueError: `keep_days` is not above 0.
        """
        if keep_days is not None and not keep_days > 0:
            raise ValueError(f"keep_days is {keep_days}. Give days above 0, or None")
        self.path = Path(path).expanduser().absolute()
        self._keep_days = keep_days
        self._cleaned_at = 0.0
        try:
            # SQLite would create a file that every user of the computer can read
            os.close(os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600))
        except OSError as error:
            raise StoreError(f"cannot open {self.path}: {error.strerror}") from error
        with self._connection(write=True) as connection:
            self._bring_up_to_date(connection)
        self._delete_old()

    def list_conversations(
        self, user: str = "", *, limit: int | None = None, search: str = ""
    ) -> list[Conversation]:
        """List the conversations of a user: the pinned ones, then the latest change first.

        Args:
            user: The user.
            limit: How many to return at most. None returns all.
            search: Words that the title or the text has to hold, each in either of them and
                without regard to capital letters. An empty text finds all.

        Returns:
            The conversations, without their messages.

        Raises:
            StoreError: The file cannot be read.
        """
        self._clean_up()
        # `instr` takes the words as they are, and `LIKE` would read % and _ in them
        words = fold(search).split()[:MAX_SEARCH_WORDS]
        has_words = "".join(
            " AND (instr(fold(title), ?) OR instr(text, ?))" for _ in words
        )
        with self._connection() as connection:
            connection.create_function("fold", 1, fold, deterministic=True)
            rows = connection.execute(
                f"SELECT {_COLUMNS} FROM conversation WHERE user = ?{has_words} "
                "ORDER BY pinned DESC, updated_at DESC, id LIMIT ?",
                (
                    user,
                    *(word for word in words for _ in range(2)),
                    -1 if limit is None else limit,
                ),
            ).fetchall()
        return [_entry(row) for row in rows]

    def find(self, user: str, conversation_id: str) -> Conversation:
        """Return the entry of one conversation.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.

        Returns:
            The entry, as `list_conversations` has it.

        Raises:
            StoreError: The user has no such conversation, or the file cannot be read.
        """
        with self._connection() as connection:
            row = connection.execute(
                f"SELECT {_COLUMNS} FROM conversation WHERE user = ? AND id = ?",
                (user, conversation_id),
            ).fetchone()
        if row is None:
            raise _unknown(conversation_id)
        return _entry(row)

    def users(self) -> list[str]:
        """List the users who have a conversation in the file, for a tool that reads it.

        Returns:
            Their names. A chat without users has an empty one.

        Raises:
            StoreError: The file cannot be read.
        """
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT DISTINCT user FROM conversation ORDER BY user"
            ).fetchall()
        return [str(row[0]) for row in rows]

    def agent_of(self, user: str, conversation_id: str) -> str:
        """Return the name of the agent that a conversation belongs to.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.

        Returns:
            The name, empty for a chat with a single agent.

        Raises:
            StoreError: The user has no such conversation, or the file cannot be read.
        """
        return self.find(user, conversation_id).agent

    def rename(self, user: str, conversation_id: str, title: str) -> None:
        """Give a conversation another title.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.
            title: The new title. A long one is cut.

        Raises:
            StoreError: The user has no such conversation, or the file cannot be written.
            ValueError: The title is empty.
        """
        title = short_title(title)
        if not title:
            raise ValueError("a conversation needs a title")
        with self._connection(write=True) as connection:
            changed = connection.execute(
                "UPDATE conversation SET title = ? WHERE user = ? AND id = ?",
                (title, user, conversation_id),
            ).rowcount
        if not changed:
            raise _unknown(conversation_id)

    def pin(self, user: str, conversation_id: str, pinned: bool = True) -> None:
        """Keep a conversation at the top of the list, or let go of it.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.
            pinned: Whether it is at the top from now on.

        Raises:
            StoreError: The user has no such conversation, or the file cannot be written.
        """
        with self._connection(write=True) as connection:
            changed = connection.execute(
                "UPDATE conversation SET pinned = ? WHERE user = ? AND id = ?",
                (int(pinned), user, conversation_id),
            ).rowcount
        if not changed:
            raise _unknown(conversation_id)

    def delete(self, user: str, conversation_id: str) -> None:
        """Delete a conversation. One that is gone already is no error.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.

        Raises:
            StoreError: The file cannot be written.
        """
        with self._connection(write=True) as connection:
            connection.execute(
                "DELETE FROM conversation WHERE user = ? AND id = ?",
                (user, conversation_id),
            )

    def load(
        self, user: str, conversation_id: str, *, after: int = 0
    ) -> tuple[int, str] | None:
        """Read what a conversation holds.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.
            after: The revision the caller has.

        Returns:
            The revision and the content, or None when the caller has the latest one.

        Raises:
            StoreError: The user has no such conversation, or the file cannot be read.
        """
        with self._connection() as connection:
            row = connection.execute(
                "SELECT revision, CASE WHEN revision > ? THEN content END "
                "FROM conversation WHERE user = ? AND id = ?",
                (after, user, conversation_id),
            ).fetchone()
        if row is None:
            raise _unknown(conversation_id)
        return None if row[1] is None else (row[0], row[1])

    def save(
        self,
        user: str,
        conversation_id: str,
        content: str,
        *,
        revision: int,
        title: str = "",
        agent: str = "",
        text: str = "",
        status: Literal["idle", "waiting"] = "idle",
    ) -> bool:
        """Write what a conversation holds, unless somebody else changed it.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.
            content: What to keep.
            revision: The revision the content was made from, 0 for a new conversation.
            title: The title of a new conversation. A later save leaves the title as it is.
            agent: The name of the agent.
            text: The words of the messages, for the search.
            status: Whether the agent waits for an answer.

        Returns:
            Whether it was written. The file then holds the next revision. False when the
            file holds another revision, or the conversation was deleted.

        Raises:
            StoreError: The file cannot be written.
        """
        self._clean_up()
        now, text = datetime.now(UTC).isoformat(), fold(text)
        with self._connection(write=True) as connection:
            if revision == 0:
                written = connection.execute(
                    "INSERT INTO conversation (user, id, agent, title, created_at, "
                    "updated_at, revision, content, text, status) "
                    "VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?, ?) ON CONFLICT DO NOTHING",
                    (
                        user,
                        conversation_id,
                        agent,
                        title,
                        now,
                        now,
                        content,
                        text,
                        status,
                    ),
                )
            else:
                written = connection.execute(
                    "UPDATE conversation SET content = ?, updated_at = ?, text = ?, "
                    "status = ?, revision = revision + 1 "
                    "WHERE user = ? AND id = ? AND revision = ?",
                    (content, now, text, status, user, conversation_id, revision),
                )
            return written.rowcount == 1

    def hold(self, user: str, conversation_id: str, holder: object) -> bool:
        """Keep a conversation for one session, until `release`.

        This works between the sessions of one program, such as two tabs of a browser.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.
            holder: The session.

        Returns:
            False when another session holds it.
        """
        return hold(self, user, conversation_id, holder)

    def is_held(self, user: str, conversation_id: str) -> bool:
        """Tell whether a session works on a conversation now.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.

        Returns:
            True between `hold` and `release`.
        """
        return is_held(self, user, conversation_id)

    def release(self, holder: object) -> None:
        """Let go of what a session holds.

        Args:
            holder: The session.
        """
        release(holder)

    def _clean_up(self) -> None:
        """Delete the old ones, which is not worth an error to somebody who does more."""
        try:
            self._delete_old()
        except StoreError as error:
            _log.warning("old conversations were not deleted: %s", error)

    def _delete_old(self) -> None:
        """Delete what `keep_days` does not keep, at most once in a while."""
        now = time.monotonic()
        if self._keep_days is None or (
            self._cleaned_at and now - self._cleaned_at < STORE_CLEANING
        ):
            return
        self._cleaned_at = now
        try:
            limit = (datetime.now(UTC) - timedelta(days=self._keep_days)).isoformat()
        except OverflowError:
            # Before the year 1, so nothing is that old
            return
        with self._connection(write=True) as connection:
            old = connection.execute(
                "SELECT user, id FROM conversation WHERE updated_at < ?", (limit,)
            ).fetchall()
            connection.executemany(
                "DELETE FROM conversation WHERE user = ? AND id = ?",
                [entry for entry in old if not self.is_held(*entry)],
            )

    @contextmanager
    def _connection(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        """Open the file for one step. A connection must stay in the thread that made it."""
        try:
            with closing(
                sqlite3.connect(self.path, timeout=STORE_TIMEOUT, isolation_level=None)
            ) as connection:
                # SQLite would leave the text of a deleted conversation in the file
                connection.execute("PRAGMA secure_delete = ON")
                # Two programs that write wait for each other here, before they read
                connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield connection
                connection.execute("COMMIT")
        except sqlite3.Error as error:
            raise StoreError(f"cannot use {self.path}: {error}") from error

    def _bring_up_to_date(self, connection: sqlite3.Connection) -> None:
        """Bring a file of an older version to this one."""
        (version,) = connection.execute("PRAGMA user_version").fetchone()
        if version > len(_VERSIONS):
            raise StoreError(
                f"{self.path} was written by a newer version of ag-ui-kit. Update the package"
            )
        if (
            version == 0
            and connection.execute("SELECT 1 FROM sqlite_schema").fetchone()
        ):
            raise StoreError(f"{self.path} is the database of another program")
        for number, script in enumerate(_VERSIONS[version:], start=version + 1):
            # Not `executescript`, which would end the transaction
            for statement in script.split(";"):
                connection.execute(statement)
            if number == _WITH_TEXT:
                _fill_text(connection)
            connection.execute(f"PRAGMA user_version = {number}")


def _fill_text(connection: sqlite3.Connection) -> None:
    """Write the words and the status of each conversation into their new columns."""
    ids = connection.execute("SELECT rowid FROM conversation").fetchall()
    for (number,) in ids:
        # One after the other, because the files of the messages are in there too
        (content,) = connection.execute(
            "SELECT content FROM conversation WHERE rowid = ?", (number,)
        ).fetchone()
        text, status = _read_content(content)
        connection.execute(
            "UPDATE conversation SET text = ?, status = ? WHERE rowid = ?",
            (fold(text), status, number),
        )


def _read_content(content: str) -> tuple[str, str]:
    """Read the words and the status out of a conversation, as far as it can be read."""
    try:
        items = [
            item for item in json.loads(content)["items"] if isinstance(item, dict)
        ]
    except (ValueError, TypeError, KeyError, RecursionError):
        # A damaged conversation must not keep the others from being opened
        return "", "idle"
    texts = [
        str(item.get("text", "")) for item in items if item.get("kind") == "message"
    ]
    asks = any(
        (item.get("kind"), item.get("status")) == ("approval", "open") for item in items
    )
    return "\n".join(texts), "waiting" if asks else "idle"


def _entry(row: tuple[Any, ...]) -> Conversation:
    """Make an entry of the columns in `_COLUMNS`."""
    return Conversation(
        id=row[0],
        title=row[1],
        agent=row[2],
        created_at=datetime.fromisoformat(row[3]),
        updated_at=datetime.fromisoformat(row[4]),
        pinned=bool(row[5]),
        status="waiting" if row[6] == "waiting" else "idle",
    )


def fold(text: str) -> str:
    """Write a text as the search compares it.

    Args:
        text: The text.

    Returns:
        The text without a difference between capital and small letters, or between two ways
        to write the same letter.
    """
    # SQLite takes no half of a surrogate pair, which a browser can send
    text = text.encode("utf-8", "replace").decode()
    return unicodedata.normalize("NFKC", text).casefold()


def short_title(text: str) -> str:
    """Make a title of a text.

    Args:
        text: The text, such as the first message.

    Returns:
        Its words on one line, cut when they are too long.
    """
    # SQLite takes no half of a surrogate pair, which a browser can send
    line = " ".join(text.encode("utf-8", "replace").decode().split())
    if len(line) <= MAX_TITLE_LENGTH:
        return line
    return line[: MAX_TITLE_LENGTH - 1].rstrip() + "…"


def _unknown(conversation_id: str) -> StoreError:
    """Return the error for an id that the user has no conversation for."""
    return StoreError(f"there is no conversation {conversation_id!r}")
