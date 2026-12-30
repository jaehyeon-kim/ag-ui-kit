# ag-ui-kit export

`ag-ui-kit export` writes each conversation of a store as a Markdown or JSON file. It needs no extra:

```bash
ag-ui-kit export conversations.db --output saved
```

The store is the file that [`ConversationStore`](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/index.md) or `ag-ui-kit serve --conversations` keeps. Without other options, the command writes the conversations of all users into the current folder, as Markdown.

- **Names:** a file that is there already stays, and the new one gets a number in its name.
- **Older store:** the command brings the store of an older version up to date, as a chat does.
- **Exit codes:** 1 when one of the conversations cannot be read, and the others are still written. 2 when nothing fits, or the store cannot be opened.

[Conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/#save-a-conversation-as-a-file) describes what the two formats hold.

______________________________________________________________________

## Help

```text
Usage: ag-ui-kit export [OPTIONS] {file}

 Write the conversations in FILE as one file each.

 A password that a user typed into a card is not in them, because the
 chat keeps none. A file that is there already stays. FILE is brought up
 to date first, and an older version of ag-ui-kit cannot open it then.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    file      <path>  SQLite file that a chat keeps its conversations   │
│                        in.                                               │
│                        [required]                                        │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --user                <str>   Only the conversations of this user.       │
│ --conversation        <str>   Only the conversation with this id.        │
│ --format              <str>   markdown to read them, or json for a       │
│                               program.                                   │
│                               [default: markdown]                        │
│ --output              <path>  Folder for the files. It is created when   │
│                               it is not there.                           │
│                               [default: .]                               │
│ --help                <bool>  Show this message and exit.                │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Write each conversation as a Markdown file into this folder

   $ ag-ui-kit export chats.db


   # Write those of one user as JSON into another folder

   $ ag-ui-kit export chats.db --user ann --format json --output saved
```
