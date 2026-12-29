"""Keeps conversations in a SQLite file, each user's apart from the others'."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from ag_ui_kit.client.errors import StoreError
from ag_ui_kit.config import MAX_TITLE_LENGTH, STORE_TIMEOUT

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
)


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


class ConversationStore:
    """The conversations of a chat in a SQLite file.

    Every method takes the user, and none returns or changes what belongs to another one.

    Example:
        ```python
        store = ConversationStore("chats.db")
        web.run("http://127.0.0.1:8000/", conversations=store)
        ```
    """

    def __init__(self, path: str | Path) -> None:
        """Open the file, or create it so that only its owner can read it.

        On Windows, a new file has the access rights of its folder.

        Args:
            path: The file. Its folder has to exist.

        Raises:
            StoreError: The file cannot be opened, is not a file of ag-ui-kit, or was
                written by a newer version.
        """
        self.path = Path(path).expanduser().absolute()
        # The conversations that a session of this program changes now
        self._held: dict[tuple[str, str], object] = {}
        try:
            # SQLite would create a file that every user of the computer can read
            os.close(os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600))
        except OSError as error:
            raise StoreError(f"cannot open {self.path}: {error.strerror}") from error
        with self._connection(write=True) as connection:
            self._bring_up_to_date(connection)

    def list_conversations(
        self, user: str = "", *, limit: int | None = None
    ) -> list[Conversation]:
        """List the conversations of a user, the one with the latest change first.

        Args:
            user: The user.
            limit: How many to return at most. None returns all.

        Returns:
            The conversations, without their messages.

        Raises:
            StoreError: The file cannot be read.
        """
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT id, title, agent, created_at, updated_at FROM conversation "
                "WHERE user = ? ORDER BY updated_at DESC, id LIMIT ?",
                (user, -1 if limit is None else limit),
            ).fetchall()
        return [
            Conversation(
                id=row[0],
                title=row[1],
                agent=row[2],
                created_at=datetime.fromisoformat(row[3]),
                updated_at=datetime.fromisoformat(row[4]),
            )
            for row in rows
        ]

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
        with self._connection() as connection:
            row = connection.execute(
                "SELECT agent FROM conversation WHERE user = ? AND id = ?",
                (user, conversation_id),
            ).fetchone()
        if row is None:
            raise _unknown(conversation_id)
        return str(row[0])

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
    ) -> bool:
        """Write what a conversation holds, unless somebody else changed it.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.
            content: What to keep.
            revision: The revision the content was made from, 0 for a new conversation.
            title: The title of a new conversation. A later save leaves the title as it is.
            agent: The name of the agent.

        Returns:
            Whether it was written. The file then holds the next revision. False when the
            file holds another revision, or the conversation was deleted.

        Raises:
            StoreError: The file cannot be written.
        """
        now = datetime.now(UTC).isoformat()
        with self._connection(write=True) as connection:
            if revision == 0:
                written = connection.execute(
                    "INSERT INTO conversation VALUES (?, ?, ?, ?, ?, ?, 1, ?) "
                    "ON CONFLICT DO NOTHING",
                    (user, conversation_id, agent, title, now, now, content),
                )
            else:
                written = connection.execute(
                    "UPDATE conversation SET content = ?, updated_at = ?, "
                    "revision = revision + 1 "
                    "WHERE user = ? AND id = ? AND revision = ?",
                    (content, now, user, conversation_id, revision),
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
        return self._held.setdefault((user, conversation_id), holder) is holder

    def is_held(self, user: str, conversation_id: str) -> bool:
        """Tell whether a session works on a conversation now.

        Args:
            user: The user it belongs to.
            conversation_id: The conversation.

        Returns:
            True between `hold` and `release`.
        """
        return (user, conversation_id) in self._held

    def release(self, holder: object) -> None:
        """Let go of what a session holds.

        Args:
            holder: The session.
        """
        self._held = {
            key: other for key, other in self._held.items() if other is not holder
        }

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
            connection.execute(f"PRAGMA user_version = {number}")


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
