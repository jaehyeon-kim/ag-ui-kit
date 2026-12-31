# Attachments

`Attachments` lets the user send files with a message, and sets which types, how large and how many. The chat takes no files without it. Import it from `ag_ui_kit`, and pass it as `attachments` to `web.run`, `web.chat` or `terminal.run`.

______________________________________________________________________

## Accept Files

This chat takes images and PDF files:

```python
photos = Attachments(
    types=["image/*", "application/pdf"], max_size=2_000_000, max_count=3
)
options = {"title": "Shop Assistant", "attachments": photos}
```

| Field       | Default                                          | Type          | What it limits                                                           |
| ----------- | ------------------------------------------------ | ------------- | ------------------------------------------------------------------------ |
| `types`     | PNG, JPEG, GIF, WebP, PDF and every kind of text | list of texts | the types of the files, such as `image/png`, or `image/*` for all images |
| `max_size`  | 5 MB (5,242,880)                                 | int above 0   | the size of each file, in bytes                                          |
| `max_count` | `5`                                              | int above 0   | the files of one message                                                 |

A wrong value raises a `ValueError`. A file that breaks a limit is not added, and the chat says why. The same happens to an empty file, and to one whose content is not of its type, such as a program with the name `photo.png`.

**Every later run sends the file again**, because a run holds the whole conversation. A low `max_size` keeps the runs small. With [`conversations`](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/index.md), the store keeps the files too.

______________________________________________________________________

## Add a File

| Step           | Web                                                                                   | Terminal                                                                                                                      |
| -------------- | ------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| Add            | the button in the message box, a file dropped on the box, or a picture pasted into it | Ctrl+P opens a line for the path, with a list of the files that fit. Up and Down choose one, Tab writes it, and Enter adds it |
| Remove         | the cross at the file                                                                 | Shift+Tab goes to the files above the message box, and Delete removes one                                                     |
| In the message | a picture, or the name of the file                                                    | the name and the size, also of a picture                                                                                      |

A terminal that writes the path of a dropped file fills in the line of Ctrl+P too.

______________________________________________________________________

## Files in a Run

A file is a part of the user's message, as AG-UI defines it: an image, audio, video or document part with the type, the content and the name. The integration of the framework gives it to the model:

| Framework                                          | Files that reach the model                             |
| -------------------------------------------------- | ------------------------------------------------------ |
| Pydantic AI, LangGraph, Strands, OpenAI Agents SDK | images, PDF and text                                   |
| Google ADK                                         | images and PDF, and a text file as part of the message |
| CrewAI                                             | images only, because every file is sent as an image    |

A model that cannot read a file ends the run with an error. Set `types` to what the model of the agent reads.

______________________________________________________________________

## Capabilities of the Agent

An agent can say in its capabilities what it takes, under `multimodal.input`. The chat reads them when the agent is an `HttpAgent` with [`capabilities_url`](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/connect-an-agent/#give-the-agent-as-an-object):

| The agent takes     | What the chat does                                                                                        |
| ------------------- | --------------------------------------------------------------------------------------------------------- |
| none of the `types` | the button is grey, and a click on it says that the agent takes no files. In the terminal, Ctrl+P says so |
| some of the `types` | a file of another type is refused with its name                                                           |
| says nothing        | the files are sent                                                                                        |

______________________________________________________________________

## Runnable Example

`docs/snippets/attachments/example.py` holds the chat with a scripted agent, and [`parcel.png`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/attachments/parcel.png) is a picture to send:

```bash
uv run --all-extras python docs/snippets/attachments/example.py web
uv run --all-extras python docs/snippets/attachments/example.py terminal
```

______________________________________________________________________

## Full Files

The file runs without `parcel.png`, which is only a picture to try:

Full files

```python
"""Lets the user send photos and PDF files. Run it with `web` or `terminal`."""

import sys

from ag_ui_kit import Attachments, ScriptedAgent
from ag_ui_kit.client.scripted import say


def look(run_input):
    """Answer with what the agent got. A real agent gives the files to its model."""
    content = run_input.messages[-1].content
    if isinstance(content, str):  # a message without files is a text
        return say("Please add a photo of the parcel.")
    names = [part.metadata["filename"] for part in content if part.type != "text"]
    return say(f"Thank you, I got **{', '.join(names)}**. A new parcel leaves today.")


agent = ScriptedAgent([look], repeat=True, delay=0.05)

photos = Attachments(
    types=["image/*", "application/pdf"], max_size=2_000_000, max_count=3
)
options = {"title": "Shop Assistant", "attachments": photos}

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agent, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
```
