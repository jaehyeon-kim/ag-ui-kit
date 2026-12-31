# Installation

ag-ui-kit is a Python package under the MIT licence. It needs Python 3.11 or later, and works on Linux, macOS and Windows.

______________________________________________________________________

## Install

A channel is the place where the chat appears. Each channel is an extra. These commands install both channels into a virtual environment:

```bash
uv venv
source .venv/bin/activate
uv pip install "ag-ui-kit[web,terminal]"
```

```bash
python -m venv .venv
source .venv/bin/activate
pip install "ag-ui-kit[web,terminal]"
```

On Windows, `.venv\Scripts\activate` takes the place of `source .venv/bin/activate`. In a uv project, `uv add "ag-ui-kit[web,terminal]"` adds the package to `pyproject.toml`. For the [command](https://jaehyeon.me/ag-ui-kit/latest/cli/index.md) alone, without Python code, `uv tool install "ag-ui-kit[web,terminal]"` is enough.

This command prints the installed version:

```bash
ag-ui-kit --version
```

______________________________________________________________________

## Extras

| Install               | What it adds                                                                                                                                |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `ag-ui-kit`           | the client, the cards, and the commands `ask`, `check`, `examples`, `export`, `validate` and `widgets`                                      |
| `ag-ui-kit[web]`      | the web channel, on [NiceGUI](https://nicegui.io/), and the command `serve`                                                                 |
| `ag-ui-kit[terminal]` | the terminal channel, on [Textual](https://textual.textualize.io/), and the command `run`                                                   |
| `ag-ui-kit[gallery]`  | the web channel, and the command `gallery`, a [page that lists and runs apps](https://jaehyeon.me/ag-ui-kit/latest/server/gallery/index.md) |
| `ag-ui-kit[mcp]`      | the command `mcp`, a server for AI coding assistants                                                                                        |
| `ag-ui-kit[all]`      | all of these                                                                                                                                |

Two extras hold a package that serves one feature. Check its licence before a program is shipped with it:

| Extra      | Package                                                  | What it does                              | Size                                                   | Licence           |
| ---------- | -------------------------------------------------------- | ----------------------------------------- | ------------------------------------------------------ | ----------------- |
| `web`      | [latex2mathml](https://pypi.org/project/latex2mathml/)   | formulas in `Markdown` and in answers     | 79 KB                                                  | MIT               |
| `terminal` | [textual-image](https://pypi.org/project/textual-image/) | pictures in a terminal that can draw them | 184 KB, and [Pillow](https://pypi.org/project/pillow/) | LGPL 3.0 or later |

______________________________________________________________________

## Choose a Channel

| Channel  | Suits                                                                             |
| -------- | --------------------------------------------------------------------------------- |
| Web      | a chat for several people, or a chat inside a page with charts and forms          |
| Terminal | work in a shell, for example over SSH, and trying an agent during its development |

Both take the same cards and almost the same [options](https://jaehyeon.me/ag-ui-kit/latest/configuration/options/index.md), so a chat can move from one to the other. The [Docker image](https://jaehyeon.me/ag-ui-kit/latest/server/docker/index.md) serves the web chat without an installation of Python.

[First Chat](https://jaehyeon.me/ag-ui-kit/latest/get-started/first-chat/index.md) opens both channels with a small agent.
