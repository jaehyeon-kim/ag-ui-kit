# Attachments

This guide lets the customers of the shop send a photo or a PDF file with their message. It builds on [Connect an Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/connect-an-agent/index.md).

## Let the User Send Files

A chat takes no files until you pass `Attachments`, which says which ones it takes:

```python
photos = Attachments(
    types=["image/*", "application/pdf"], max_size=2_000_000, max_count=3
)
options = {"title": "Shop Assistant", "attachments": photos}
```

With `web.run(agent, **options)`, the message box has a button that opens the files of the computer. The user can also drop files on the box, or paste a picture into it. The files stand in the box until the message is sent, and the cross at each one removes it.

With `terminal.run(agent, **options)`, Ctrl+P opens a line for the path of a file, and lists the files that fit to what is typed. Up and Down choose one, Tab writes it, and Enter adds it. A terminal that writes the path of a dropped file fills in the line too. The added files stand above the message box. Shift+Tab goes to them, and Delete removes one. In the message, the terminal shows a file by its name and size, and a picture too.

| Field       | Default                                          | What it limits                                                           |
| ----------- | ------------------------------------------------ | ------------------------------------------------------------------------ |
| `types`     | PNG, JPEG, GIF, WebP, PDF and every kind of text | the types of the files, such as `image/png`, or `image/*` for all images |
| `max_size`  | 5 MB                                             | the size of each file, in bytes                                          |
| `max_count` | 5                                                | the files of one message                                                 |

A file that breaks a limit is not added, and the chat says why. The same happens to an empty file, and to one whose content is not of its type, such as a program with the name `photo.png`.

Every run sends the whole conversation, so a file goes to the agent again with each later message. Keep `max_size` low for an agent that is far away. With [`conversations`](https://jaehyeon.me/ag-ui-kit/latest/guides/conversations/index.md), the files are kept in the store too.

## What the Agent Gets

The files are parts of the user's message, as AG-UI defines them: an image, audio, video or document part with the type, the content and the name of the file. The integration of the framework gives them to the model:

| Framework                                          | Files that reach the model                             |
| -------------------------------------------------- | ------------------------------------------------------ |
| Pydantic AI, LangGraph, Strands, OpenAI Agents SDK | images, PDF and text                                   |
| Google ADK                                         | images and PDF, and a text file as part of the message |
| CrewAI                                             | images only, because every file is sent as an image    |

Whether the model reads them is a matter of the model, and one that does not ends the run with an error. Allow only the `types` that yours reads.

## Agents That Take No Files

An agent can say in its capabilities what it takes, under `multimodal.input`. With [`capabilities_url`](https://jaehyeon.me/ag-ui-kit/latest/guides/connect-an-agent/#give-the-agent-as-an-object), the chat asks for them:

- **None of your `types`:** the button is grey, and a click on it says that the agent takes no files. In the terminal, Ctrl+P says so.
- **Some of them:** a file of another type is refused with its name.
- **Nothing said:** the chat sends the files.

## Runnable Example

[`docs/snippets/attachments/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.3.0/docs/snippets/attachments/example.py) holds the chat with a scripted agent, and [`parcel.png`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.3.0/docs/snippets/attachments/parcel.png) is a picture to try it with:

```bash
uv run --all-extras python docs/snippets/attachments/example.py web
uv run --all-extras python docs/snippets/attachments/example.py terminal
```
