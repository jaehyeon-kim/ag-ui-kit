# Conversations

The option `conversations` keeps the conversations of a chat in a store, and shows them in a list. Without it, a chat holds its messages in memory and forgets them when the page or the program ends. `ConversationStore` keeps them in a SQLite file and needs no extra.

______________________________________________________________________

## Keep the Conversations

`ConversationStore` takes the path of a file and creates it when it does not exist. Pass the store as `conversations` to `web.run`, `web.chat` or `terminal.run`:

```python
options = {
    "title": "Shop Assistant",
    "conversations": ConversationStore("conversations.db"),
    "suggestions": ["Which orders are late?", "What sold best this week?"],
}
```

| Argument    | Default | Type           | What it does                                                                                                            |
| ----------- | ------- | -------------- | ----------------------------------------------------------------------------------------------------------------------- |
| `path`      |         | path           | the SQLite file. A folder that does not exist raises a `StoreError`                                                     |
| `keep_days` | `None`  | number above 0 | deletes a conversation after so many days without a change, for every user and also when it is pinned. `None` keeps all |

The web page shows the list beside the chat. On a narrow window, the button in the title bar opens it. In the terminal, Ctrl+L shows the list in place of the chat. On the web, the menu at the end of an entry holds its steps:

| Step                 | Key in the terminal | What it does                                                                                          |
| -------------------- | ------------------- | ----------------------------------------------------------------------------------------------------- |
| New conversation     | N                   | starts an empty chat, and keeps the one before                                                        |
| Search               | /                   | shows the conversations that hold every word, in the title or in a message. At most ten words count   |
| Pin                  | P                   | keeps the conversation at the top of the list, above the latest ones                                  |
| Rename               | R                   | changes the title, which is the start of the first message until then                                 |
| Save                 | E                   | [writes a file](#save-a-conversation-as-a-file)                                                       |
| Delete               | D                   | asks, and then removes the conversation from the store, but not from an agent that keeps its own copy |
| Delete conversations | Shift+D             | asks, and then removes all of them, or those without a change for 30 days that are not pinned         |

A conversation in which the agent works cannot be deleted, and stays when the user deletes all of them.

An opened conversation goes on under the same `thread_id`, so an agent that keeps its threads continues where it was.

The file holds the messages, the shared state, the titles and the times:

- **Access:** only the user of the computer who runs the chat can read the file. Its content is not encrypted.
- **Versions:** a new version of ag-ui-kit brings the file of an older one up to date. The older version cannot open the file after that, so stop every program that uses the file before an update.
- **Two programs:** a page and a terminal chat can use one file. While the agent answers in one of them, the other one says so and keeps the text in its message box. When both change a conversation at the same time, the later one goes on with a copy, so neither loses a message.

______________________________________________________________________

## Leave While the Agent Works

The agent works on when the user loads the page again, closes it, loses the connection or opens another conversation. The list marks the conversations in which the agent works, and those in which it waits for an answer. An opened conversation shows the answer as far as it is, and the answer goes on from there.

`keep_running` of `web.run` and `web.chat` limits a run that no page shows:

| `keep_running`            | What happens                                    |
| ------------------------- | ----------------------------------------------- |
| `3600.0`                  | the run ends after an hour. This is the default |
| another number of seconds | the run ends after that time                    |
| `0`                       | the run ends with its page                      |
| `None`                    | the run has no limit                            |

- **Second tab or device:** when the same user opens the conversation there, it shows the answer as it arrives. It can also send, stop the agent and answer a question.
- **`web.chat`:** all of this needs `user`, because the chat cannot know otherwise whose page opens next. Without `user`, a run ends with the page.
- **Front-end tools:** a tool that draws on the page has no page while nobody watches. A tool that only computes or calls a service works as before.
- **Terminal:** the agent works on in another conversation. Its runs end with the program.

______________________________________________________________________

## Save a Conversation as a File

The menu of a conversation saves it in one of two formats. The browser downloads the file, and the terminal puts it into the current folder and says its name:

| Step             | What the file holds                                         |
| ---------------- | ----------------------------------------------------------- |
| Save as Markdown | the text of the conversation, to read or to pass on         |
| Save as JSON     | the messages, the shared state and the times, for a program |

A password that the user typed into a card is not in the file, because the chat keeps none.

HTML that the agent wrote is a text in the Markdown file, so that no viewer runs it. A block of code between fences and code in backticks on one line stay as they are. In code that is only indented, or whose backticks stand on two lines, `<` is written as `&lt;`.

`ag-ui-kit export` writes a file for every conversation of a store:

```bash
ag-ui-kit export conversations.db --output saved
```

[`ag-ui-kit export`](https://jaehyeon.me/ag-ui-kit/latest/cli/export/index.md) lists its options, such as the conversations of one user or JSON as the format, and its exit codes.

______________________________________________________________________

## Continue in a New Conversation

The button **Continue in a new conversation** below a message starts another conversation from there, and the old one stays as it is. In the terminal, go to the message with Ctrl+O or Ctrl+B and press B.

- **From an answer**, the new conversation holds everything up to it.
- **From a message of the user**, it holds everything before it. The message goes into the message box, where the user changes it.

The new conversation starts with the shared state as it is now. What a tool did, such as a cancelled order, stays done. The button is shown only while no run goes on and no question is open.

______________________________________________________________________

## Separate the Users

`user` of `web.run` is a function without arguments that returns the name of the user, sync or async. It runs once for each page:

```python
def user():
    """Read the name of the user, which the login in front of the page adds."""
    return ui.context.client.request.headers.get("X-Forwarded-User")


if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop Assistant",
        conversations=ConversationStore("conversations.db"),
        user=user,
        host="0.0.0.0",
        show=False,
    )
```

A user finds only their own conversations. The id of another user's conversation gives the same error as an id that does not exist.

| Case                                            | What happens                                           |
| ----------------------------------------------- | ------------------------------------------------------ |
| `user` returns nothing                          | the chat works and keeps nothing                       |
| no `user`, and `host` is this computer          | everybody on this computer sees the same conversations |
| no `user`, and other computers can reach `host` | `web.run` raises a `ValueError`                        |

The function has to return a name that a visitor cannot choose. With a header, as above, two things must hold:

- The login replaces a header of this name that comes from outside.
- The page can be reached only through the login.

[`ag-ui-kit serve --user-header`](https://jaehyeon.me/ag-ui-kit/latest/server/login-and-https/#login-proxy) checks the second: it takes the header only from the addresses in `FORWARDED_ALLOW_IPS`. The proxy still has to replace a header that comes from outside. `web.chat` takes the name itself as `user`, because the page around it already knows who opened it. `terminal.run` takes the name too, for a file that several people share.

______________________________________________________________________

## Open Approvals

A conversation can end with a question, such as whether to [cancel an order](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/approvals/index.md). After it is opened again, the user can still answer. The card says "Expired" when the question has ended:

- The time that the agent set for the answer has passed.
- The agent does not know the question any more and refuses the answer.

______________________________________________________________________

## Custom Store

`conversations` takes any object with the methods of [`Store`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Store), for example one that uses the database of an application. This one keeps everything in memory:

```python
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
```

The chat calls each method in a thread, and two of them can run at the same time. Three rules keep the messages safe:

- **`save`** writes only when the store still holds `revision`, and returns whether it did. The check and the write are one step, which a database does with a condition in its `UPDATE`.
- **`content`** is a text that only the chat reads. `title`, `agent`, `status` and `text`, which holds the words for the search, come beside it.
- **Every method** takes the user and touches nothing of another one.

A method reports a conversation that does not exist, or a database that does not answer, with a `StoreError`.

______________________________________________________________________

## Store API

[`ChatSession`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.ChatSession) has the steps of the list as async methods, for an interface without the list of a channel:

| Method                                      | What it does                                                                              |
| ------------------------------------------- | ----------------------------------------------------------------------------------------- |
| `list_conversations(limit=None, search="")` | returns the conversations of the user, the pinned ones first                              |
| `new()`, `open(id)`                         | starts another conversation, or goes on with an earlier one                               |
| `rename(id, title)`, `pin(id, pinned=True)` | changes the entry                                                                         |
| `branch(message_id)`                        | [continues in a new conversation](#continue-in-a-new-conversation)                        |
| `export(id, form="markdown")`               | returns the name and the text of a file                                                   |
| `delete(id)`, `delete_all(older_than=None)` | removes one, or all without a change for longer than `older_than`, which is a `timedelta` |

On a `ChatSession` of its own, `new` and `open` raise a `ChatBusyError` while a run goes on. The session of `web.run`, `web.chat` and `terminal.run` lets the run go on when the chat has a store. A conversation that the user does not have gives a `StoreError`.

[`ConversationStore`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.ConversationStore) has methods that take the user, for example `list_conversations(user)` and `delete(user, id)` to remove the conversations of somebody who leaves. `users()` lists the names.

______________________________________________________________________

## Runnable Example

`docs/snippets/conversations/example.py` holds the first chat. After a restart of the program, the conversation is in the list:

```bash
uv run --all-extras python docs/snippets/conversations/example.py web
uv run --all-extras python docs/snippets/conversations/example.py terminal
```

`users.py` in the same folder holds the chat with users, and `own_store.py` the custom store.

______________________________________________________________________

## Full Files

example.py

```python
"""Keeps the conversations of a chat in a file. Run it with `web` or `terminal`."""

import sys

from ag_ui_kit import ConversationStore, ScriptedAgent
from ag_ui_kit.client.scripted import say


def answer(run_input):
    """Answer from the last message, as an agent does."""
    if "late" in run_input.messages[-1].content:
        return say("Orders **1041**, **1042** and **1044** are late.")
    return say("The wool scarf sold best this week, 38 times.")


agent = ScriptedAgent([answer], repeat=True)

options = {
    "title": "Shop Assistant",
    "conversations": ConversationStore("conversations.db"),
    "suggestions": ["Which orders are late?", "What sold best this week?"],
}

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agent, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
```

users.py

```python
"""Gives each user their own conversations, by the name that the login passes on."""

from nicegui import ui

from ag_ui_kit import ConversationStore, ScriptedAgent, web
from ag_ui_kit.client.scripted import say

agent = ScriptedAgent([say("Orders **1041** and **1042** are late.")], repeat=True)


def user():
    """Read the name of the user, which the login in front of the page adds."""
    return ui.context.client.request.headers.get("X-Forwarded-User")


if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop Assistant",
        conversations=ConversationStore("conversations.db"),
        user=user,
        host="0.0.0.0",
        show=False,
    )
```

own_store.py

```python
"""A custom store, which keeps the conversations of a chat in memory."""

import threading
from dataclasses import replace
from datetime import UTC, datetime

from ag_ui_kit import Conversation, ScriptedAgent, Store, StoreError, web
from ag_ui_kit.client.scripted import say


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


agent = ScriptedAgent([say("Orders **1041** and **1042** are late.")], repeat=True)

if __name__ in {"__main__", "__mp_main__"}:
    web.run(agent, title="Shop Assistant", conversations=MemoryStore())
```
