# Conversations

A chat forgets its messages when the page or the program ends. This guide lets the Shop Assistant keep them in a file, so that the staff can go on with an earlier conversation. It builds on [Getting Started](../getting-started.md#open-it-in-the-browser).

## Keep the Conversations

`ConversationStore` takes the path of a file and creates it when it does not exist. Pass the store as `conversations`:

```python title="docs/snippets/conversations/example.py:store" hl_lines="3"
options = {
    "title": "Shop Assistant",
    "conversations": ConversationStore("conversations.db"),
    "suggestions": ["Which orders are late?", "What sold best this week?"],
}
```

`web.run(agent, **options)` shows the conversations in a list beside the chat, with the latest one first. On a narrow window it opens with the button in the title bar. After `terminal.run(agent, **options)`, Ctrl+L shows the list in place of the chat.

=== "Web"

    ![The user opens an earlier conversation from the list beside the chat, asks one more question in it, and starts a new conversation](../assets/moving/conversations-web.gif)

=== "Terminal"

    ![In a terminal, the user opens the list of conversations, goes on with an earlier one, and starts a new one from the list](../assets/moving/conversations-terminal.gif)

In the terminal, Enter opens the chosen conversation, and the last line names the keys for the rest.

- **New conversation** starts an empty chat, and keeps the one before.
- **The title** is the first message, until the user gives another one with Rename.
- **Delete** asks first. It removes the conversation from the file, but not from an agent that keeps its own copy.
- **An opened conversation** goes on under the same `thread_id`, so an agent that keeps its threads continues where it was.

The file is a SQLite database with the messages, the shared state, the titles and the times. Only the user of the computer who runs the chat can read it. Its content is not encrypted. A new version of ag-ui-kit opens the file of an older one.

## Give Each User Their Own

Without a user, everybody who opens the page would see the same conversations. So `web.run` refuses `conversations` on an address that other computers can reach, unless `user` names the person. `user` is a function without arguments that runs once for each page:

```python title="docs/snippets/conversations/users.py:user" hl_lines="3 11"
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

A user finds only their own conversations. The id of another user's conversation gives the same error as an id that does not exist. When `user` returns nothing, the chat works and keeps nothing.

The function has to return a name that a visitor cannot choose. With a header, as above, two things must hold:

- The login replaces a header of this name that comes from outside.
- The page can be reached only through the login.

`web.chat` takes the name itself as `user`, because your own page already knows who opened it. `terminal.run` takes the name too, for a file that several people share.

## Two Windows on One Conversation

A conversation can be open in two windows. The second one reads the new messages before it sends its own. While the agent answers in one window, the other one says so, and the text stays in its message box.

When two programs use one file and change the same conversation at the same time, the later one goes on with a copy. Neither loses a message.

## Open Approvals

A conversation can end with a question, such as whether to [cancel an order](approvals.md). After it is opened again, the user can still answer. Two cases end the question, and the card then says "Expired":

- The time that the agent set for the answer has passed.
- The agent does not know the question any more and refuses the answer.

## Use the Store in Your Code

[`ChatSession`](../api.md#ag_ui_kit.ChatSession) has the same steps for an interface of your own: `list_conversations`, `new`, `open`, `rename` and `delete`. [`ConversationStore`](../api.md#ag_ui_kit.ConversationStore) has methods that take the user, for example to delete the conversations of somebody who leaves.

## Runnable Example

[`docs/snippets/conversations/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/conversations/example.py) holds the first chat. Ask something, stop the program and start it again to find the conversation in the list:

```bash
uv run --all-extras python docs/snippets/conversations/example.py web
uv run --all-extras python docs/snippets/conversations/example.py terminal
```

[`docs/snippets/conversations/users.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/conversations/users.py) holds the chat with users.
