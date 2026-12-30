"""A custom store, which keeps the conversations of a chat in memory."""

import threading
from dataclasses import replace
from datetime import UTC, datetime

from ag_ui_kit import Conversation, ScriptedAgent, Store, StoreError, web
from ag_ui_kit.client.scripted import say


# --8<-- [start:store]
class MemoryStore(Store):
    """Keeps the conversations until the program ends."""

    def __init__(self):
        self.lock = threading.Lock()
        # By user and id: the entry of the list, the revision, the content and its words
        self.rows = {}

    def list_conversations(self, user="", *, limit=None, search=""):
        with self.lock:
            rows = [row for (name, _), row in self.rows.items() if name == user]
        words = search.casefold().split()
        found = [
            entry
            for entry, _, _, text in rows
            if all(word in f"{entry.title} {text}".casefold() for word in words)
        ]
        found.sort(key=lambda entry: (entry.pinned, entry.updated_at), reverse=True)
        return found[:limit]

    def find(self, user, conversation_id):
        return self.row(user, conversation_id)[0]

    def load(self, user, conversation_id, *, after=0):
        _, revision, content, _ = self.row(user, conversation_id)
        return None if revision == after else (revision, content)

    def save(self, user, conversation_id, content, *, revision, **about):
        key, now = (user, conversation_id), datetime.now(UTC)
        # Nobody else may write between the look at the revision and the change
        with self.lock:
            entry, latest, _, _ = self.rows.get(key, (None, 0, "", ""))
            if revision != latest:
                return False
            if entry is None:
                title = about.get("title", "")
                entry = Conversation(
                    id=conversation_id, title=title, created_at=now, updated_at=now
                )
            entry = replace(
                entry,
                agent=about.get("agent", ""),
                status=about.get("status", "idle"),
                updated_at=now,
            )
            self.rows[key] = (entry, revision + 1, content, about.get("text", ""))
        return True

    def rename(self, user, conversation_id, title):
        if not title.strip():
            raise ValueError("the title is empty")
        self.change(user, conversation_id, title=title.strip())

    def pin(self, user, conversation_id, pinned=True):
        self.change(user, conversation_id, pinned=pinned)

    def delete(self, user, conversation_id):
        with self.lock:
            self.rows.pop((user, conversation_id), None)

    def row(self, user, conversation_id):
        """Find a conversation, and never one of another user."""
        try:
            return self.rows[user, conversation_id]
        except KeyError:
            raise StoreError("there is no such conversation") from None

    def change(self, user, conversation_id, **values):
        """Change the entry in the list."""
        with self.lock:
            entry, *rest = self.row(user, conversation_id)
            self.rows[user, conversation_id] = (replace(entry, **values), *rest)


# --8<-- [end:store]

agent = ScriptedAgent([say("Orders **1041** and **1042** are late.")], repeat=True)

if __name__ in {"__main__", "__mp_main__"}:
    web.run(agent, title="Shop Assistant", conversations=MemoryStore())
