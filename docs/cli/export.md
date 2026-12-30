# ag-ui-kit export

`ag-ui-kit export` writes each conversation of a store as a Markdown or JSON file. It needs no extra:

```bash
ag-ui-kit export conversations.db --output saved
```

The store is the file that [`ConversationStore`](../guides/chat-features/conversations.md) or `ag-ui-kit serve --conversations` keeps. Without other options, the command writes the conversations of all users into the current folder, as Markdown.

- **Names:** a file that is there already stays, and the new one gets a number in its name.
- **Older store:** the command brings the store of an older version up to date, as a chat does.
- **Exit codes:** 1 when one of the conversations cannot be read, and the others are still written. 2 when nothing fits, or the store cannot be opened.

[Conversations](../guides/chat-features/conversations.md#save-a-conversation-as-a-file) describes what the two formats hold.

---

## Help

<!-- help: ag-ui-kit export -->
