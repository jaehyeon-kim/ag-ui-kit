# Gallery

`ag-ui-kit gallery` is a web page that lists applications, and opens each of them with one click. An application, or app, is a folder with an agent and its web chat. The gallery installs the packages of an app, starts its programs when a user opens it, and stops them when nobody uses it. The [Docker image](https://jaehyeon.me/ag-ui-kit/latest/server/docker/index.md) holds the gallery and the three [examples](https://jaehyeon.me/ag-ui-kit/latest/examples/index.md).

| Task                                        | Use                                                                       |
| ------------------------------------------- | ------------------------------------------------------------------------- |
| several apps at one address, with one login | the gallery                                                               |
| the three examples without an installation  | the gallery in the Docker image                                           |
| one chat for an agent that already runs     | [`ag-ui-kit serve`](https://jaehyeon.me/ag-ui-kit/latest/server/index.md) |

______________________________________________________________________

## Start the Gallery

Save this file as `compose.yaml` in an empty folder:

```yaml
services:
  gallery:
    image: ghcr.io/jaehyeon-kim/ag-ui-kit:0.6.0
    command: ag-ui-kit gallery
    environment:
      AG_UI_KIT_PASSWORD: ${AG_UI_KIT_PASSWORD:?is not set}
      # The key of a model in the cloud, for the apps that name one
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY:-}
      OPENAI_API_KEY: ${OPENAI_API_KEY:-}
      GOOGLE_API_KEY: ${GOOGLE_API_KEY:-}
    ports:
      - "127.0.0.1:8080:8080"
    volumes:
      - gallery:/data
    # Gives the container the address of this computer on Linux too
    extra_hosts:
      - "host.docker.internal:host-gateway"

volumes:
  gallery:
```

Then set a password, and start the container:

```bash
export AG_UI_KIT_PASSWORD='the password'
docker compose up --detach --wait
```

Open `http://127.0.0.1:8080`, and log in as `user` with this password. [Login and HTTPS](https://jaehyeon.me/ag-ui-kit/latest/server/login-and-https/index.md) describes several users and a login proxy, which work in the same way here.

Without Docker, the extra `gallery` adds the command. This gallery starts without the examples, and keeps the apps in the folder `gallery`:

```bash
uv pip install "ag-ui-kit[gallery]"
ag-ui-kit gallery
```

**Give a login only to people who may run programs on this computer.** An app is code that runs in the container, or on the computer without Docker. The apps have separate packages and programs, but one app can read the files of another. On an address that other computers reach, the gallery does not start without a login.

______________________________________________________________________

## Data of the Examples

The examples read PostgreSQL, and a [desflow](https://jaehyeon.me/desflow/) server fills it. [odctl](https://jaehyeon.me/odctl/) starts both. Save this file as `services.yaml` beside `compose.yaml`. It puts the gallery into the network of odctl:

```yaml
services:
  gallery:
    environment:
      DESFLOW_URL: http://desflow:8090
      SUPPORT_DESK_DB: postgresql://user:password@postgres:5432/odctl
      WAREHOUSE_DB: postgresql://user:password@postgres:5432/odctl
      DISPATCH_DB: postgresql://user:password@postgres:5432/odctl

networks:
  default:
    name: odctl
    external: true
```

Start the services first, and then the gallery with both files:

```bash
odctl up desflow-lite
docker compose --file compose.yaml --file services.yaml up --detach --wait
```

- **Loading:** the gallery loads the data of the three examples when it starts, which takes a few seconds. Until then, an example has the status Starting.
- **A missing service:** the entry of the example says which service does not answer. The gallery tries again every five seconds. Custom apps do not wait for it.
- **Restart:** each start of the gallery loads the first data again, with dates that end today or yesterday. Changes that a user made in an example are gone.
- **Model:** each example uses `ollama:qwen3.5:4b`. [Ollama](https://ollama.com/) runs on the host, after `ollama pull qwen3.5:4b`, and needs no key.

______________________________________________________________________

## App Format

An app is a folder with an `app.yaml`, its programs and a `requirements.txt`. This one is in the folder `invoices`:

```yaml
title: Invoices
description: Answers questions about unpaid invoices
icon: 🧾
model: ollama:qwen3.5:4b
agent: agent.py
web: web.py
```

| Field         | Default                       | What it is                                                               |
| ------------- | ----------------------------- | ------------------------------------------------------------------------ |
| `title`       | none, it is needed            | the name in the list, at most 100 characters                             |
| `description` | none                          | a sentence below the title, at most 300 characters                       |
| `icon`        | the first letter of the title | a picture in the folder, an emoji, or up to three letters                |
| `model`       | none                          | the language model with its provider                                     |
| `agent`       | `agent.py`                    | the program of the agent, or the address of an agent that already runs   |
| `web`         | `web.py`                      | the program of the chat                                                  |
| `data`        | none                          | a program that loads the data. The gallery runs it for the examples only |
| `variables`   | none                          | names of more variables of the gallery that the app may read             |

The gallery starts both programs on free ports, and tells them in variables:

| Variable                                             | What it holds                                          | Who reads it                                      |
| ---------------------------------------------------- | ------------------------------------------------------ | ------------------------------------------------- |
| `AGENT_PORT`                                         | the port of the agent                                  | `agent.py`                                        |
| `AGENT_URL`                                          | the address of the agent                               | `web.py`                                          |
| `WEB_PORT`                                           | the port of the chat                                   | `web.py`                                          |
| `LLM_MODEL`                                          | `model` of `app.yaml`                                  | `agent.py`                                        |
| `OLLAMA_BASE_URL`                                    | the address of Ollama, for a model of Ollama           | the client of the model                           |
| the key of the provider, such as `ANTHROPIC_API_KEY` | its value in the gallery, for a model of this provider | the client of the model                           |
| `AG_UI_KIT_GALLERY`                                  | `true`                                                 | a program that behaves differently in the gallery |
| `NICEGUI_STORAGE_PATH`                               | a folder of the app for the storage of NiceGUI         | NiceGUI                                           |

The agent takes its model and its port from there. With the defaults, the same file also runs without the gallery:

```python
agent = Agent(
    os.environ.get("LLM_MODEL", "ollama:qwen3.5:4b"),
    instructions="You help the staff of a shop with its unpaid invoices.",
)
```

```python
if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("AGENT_PORT", "8000")))
```

The chat takes its port and the address of the agent:

```python
"""The chat with the agent of agent.py."""

import os
from urllib.parse import unquote

from nicegui import ui

from ag_ui_kit import ConversationStore, web


def user():
    """Return the name of the user who has logged in to the gallery."""
    headers = ui.context.client.request.headers
    return unquote(headers.get("X-Forwarded-User", "local"))


web.run(
    os.environ.get("AGENT_URL", "http://127.0.0.1:8000"),
    title="Invoices",
    suggestions=["Which invoices are late?"],
    conversations=ConversationStore("conversations.db"),
    user=user,
    port=int(os.environ.get("WEB_PORT", "8080")),
    show=False,
)
```

`requirements.txt` names the packages of both programs:

```text
ag-ui-kit[web]>=0.6.0
pydantic-ai-slim[ag-ui,openai]>=2.84.0
uvicorn>=0.38.0
```

- **User:** the header `X-Forwarded-User` holds the name of the user who has logged in to the gallery. The gallery removes a header of this name that a visitor sends.
- **Files:** a program runs in the folder of its app and may write there, such as `conversations.db`.
- **Paths:** the app is served under `/apps/`, its name and a slash. NiceGUI adds this path to its own addresses. A program that writes an address itself adds the header `X-Forwarded-Prefix` before it.

[`ag-ui-kit apps check`](https://jaehyeon.me/ag-ui-kit/latest/cli/apps/#ag-ui-kit-apps-check) finds a wrong field or a missing file without starting the app:

```bash
ag-ui-kit apps check invoices
```

______________________________________________________________________

## Models and Keys

Each app names its own model in `app.yaml`. No setting of the gallery changes it. The provider before the colon decides which key the app gets:

| `model`                       | What it needs                   |
| ----------------------------- | ------------------------------- |
| `ollama:qwen3.5:4b`           | the model in Ollama, and no key |
| `anthropic:claude-sonnet-5-6` | `ANTHROPIC_API_KEY`             |
| `openai:gpt-5.6-sol`          | `OPENAI_API_KEY`                |
| `google:gemini-3.8-flash`     | `GOOGLE_API_KEY`                |

Set the key in the shell that starts the gallery. All apps of one provider share it:

```bash
export ANTHROPIC_API_KEY='the key'
docker compose up --detach --wait
```

- **Missing key:** the app does not start, and its entry names the variable to set.
- **Other keys:** an app sees only the key of its own provider and the names in `variables`. The log of the gallery hides the values of keys and passwords.
- **Address of Ollama:** in the image, it is Ollama on the host. `LLM_BASE_URL` sets another one. On Linux, Ollama has to [listen on more than `127.0.0.1`](https://jaehyeon.me/ag-ui-kit/latest/server/docker/#start-the-chat).
- **Another model:** change `model` in the folder, upload it again, and delete the first upload. An example works in the same way: [`ag-ui-kit examples get`](https://jaehyeon.me/ag-ui-kit/latest/cli/examples/index.md) downloads its folder, and the upload stands beside the example of the image.

______________________________________________________________________

## Upload and Delete

**Upload** on the page takes a zip file of the folder. A command does the same from a shell. It leaves out files such as `.env`, `.git` and `.venv`:

```bash
export AG_UI_KIT_PASSWORD='the password'
ag-ui-kit apps upload invoices
ag-ui-kit apps list
ag-ui-kit apps delete invoices
```

- **Name:** the gallery makes it from the title, in small letters with hyphens. A second upload of the same title gets the next number, such as `invoices-2`, and both stay.
- **Packages:** uv installs `requirements.txt` into an environment of the app, from PyPI. A folder `wheels` in the zip file takes the place of PyPI, for a gallery without internet. The wheels have to fit Linux and the processor of the container.
- **Delete:** removes the code, the packages and the conversations of the app. Tables that it made in a database stay.
- **Limits:** a zip file has at most 200 MB, 1 GB when it is unpacked, and 10,000 files.
- **Upgrade:** the volume keeps the apps when the container is replaced. After a change of the Python version, the gallery installs their packages again.

______________________________________________________________________

## Agent That Already Runs

An agent that runs elsewhere needs no upload. `AG_UI_KIT_AGENT` names its address as the gallery reaches it, such as `http://host.docker.internal:8000/` for a program on the host. Save this file as `agent.yaml` beside `compose.yaml`, and add it to the command that starts the gallery with `--file agent.yaml`:

```yaml
services:
  gallery:
    environment:
      AG_UI_KIT_AGENT: http://host.docker.internal:8000/
      AG_UI_KIT_TITLE: Order Assistant
```

The agent is then under Custom Apps, with the chat of [`ag-ui-kit serve`](https://jaehyeon.me/ag-ui-kit/latest/server/index.md). [Settings](https://jaehyeon.me/ag-ui-kit/latest/server/settings/#chat) lists the variables for its colours, its headers and its conversations. It stays in the list as long as the variable names it. For more than one such agent, or for a chat with cards, upload an app whose `agent` is an address.

______________________________________________________________________

## Status of an App

| Status     | What it means                                            |
| ---------- | -------------------------------------------------------- |
| Installing | uv installs the packages                                 |
| Ready      | the app starts when a user opens it                      |
| Starting   | the programs start, or the data of an example is loading |
| Running    | the app answers                                          |
| Failed     | the entry gives the reason and the last lines of the log |

- **Stop:** after 15 minutes without an open page and without a run of the agent, the app stops. `AG_UI_KIT_GALLERY_IDLE` sets the minutes. The gallery does not see the runs of an agent at another address, so an app with one stops after an hour without a page.
- **Crash:** an app that ends by itself starts again, three times at most.
- **Memory:** a running example takes about 250 MB, and the gallery about 120 MB.

______________________________________________________________________

## Full Files

The files of the folder `invoices`, and the two Compose files:

compose.yaml

```yaml
services:
  gallery:
    image: ghcr.io/jaehyeon-kim/ag-ui-kit:0.6.0
    command: ag-ui-kit gallery
    environment:
      AG_UI_KIT_PASSWORD: ${AG_UI_KIT_PASSWORD:?is not set}
      # The key of a model in the cloud, for the apps that name one
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY:-}
      OPENAI_API_KEY: ${OPENAI_API_KEY:-}
      GOOGLE_API_KEY: ${GOOGLE_API_KEY:-}
    ports:
      - "127.0.0.1:8080:8080"
    volumes:
      - gallery:/data
    # Gives the container the address of this computer on Linux too
    extra_hosts:
      - "host.docker.internal:host-gateway"

volumes:
  gallery:
```

services.yaml

```yaml
services:
  gallery:
    environment:
      DESFLOW_URL: http://desflow:8090
      SUPPORT_DESK_DB: postgresql://user:password@postgres:5432/odctl
      WAREHOUSE_DB: postgresql://user:password@postgres:5432/odctl
      DISPATCH_DB: postgresql://user:password@postgres:5432/odctl

networks:
  default:
    name: odctl
    external: true
```

app.yaml

```yaml
title: Invoices
description: Answers questions about unpaid invoices
icon: 🧾
model: ollama:qwen3.5:4b
agent: agent.py
web: web.py
```

agent.py

```python
"""An agent that knows the unpaid invoices of a shop."""

import os

import uvicorn
from pydantic_ai import Agent
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.routing import Route

agent = Agent(
    os.environ.get("LLM_MODEL", "ollama:qwen3.5:4b"),
    instructions="You help the staff of a shop with its unpaid invoices.",
)


@agent.tool_plain
def unpaid_invoices() -> list[dict[str, str | int]]:
    """List the unpaid invoices, with the amount in dollars and the days they are late."""
    return [
        {"invoice": 2041, "customer": "North Cafe", "amount": 180, "days_late": 12},
        {"invoice": 2044, "customer": "Hill Hotel", "amount": 640, "days_late": 3},
    ]


async def run(request):
    """Answer one AG-UI run."""
    return await AGUIAdapter.dispatch_request(request, agent=agent)


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("AGENT_PORT", "8000")))
```

web.py

```python
"""The chat with the agent of agent.py."""

import os
from urllib.parse import unquote

from nicegui import ui

from ag_ui_kit import ConversationStore, web


def user():
    """Return the name of the user who has logged in to the gallery."""
    headers = ui.context.client.request.headers
    return unquote(headers.get("X-Forwarded-User", "local"))


web.run(
    os.environ.get("AGENT_URL", "http://127.0.0.1:8000"),
    title="Invoices",
    suggestions=["Which invoices are late?"],
    conversations=ConversationStore("conversations.db"),
    user=user,
    port=int(os.environ.get("WEB_PORT", "8080")),
    show=False,
)
```

requirements.txt

```text
ag-ui-kit[web]>=0.6.0
pydantic-ai-slim[ag-ui,openai]>=2.84.0
uvicorn>=0.38.0
```

agent.yaml

```yaml
services:
  gallery:
    environment:
      AG_UI_KIT_AGENT: http://host.docker.internal:8000/
      AG_UI_KIT_TITLE: Order Assistant
```
