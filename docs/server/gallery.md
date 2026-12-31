# Gallery

`ag-ui-kit gallery` is a web page that lists applications, and opens each of them with one click. An application, or app, is a folder with an agent and its web chat. The gallery installs the packages of an app, starts its programs when a user opens it, and stops them when nobody uses it. The [Docker image](docker.md) holds the gallery and the three [examples](../examples/index.md).

![The gallery opens the Support Desk, which answers a question about an order, and then goes back to the list and opens Warehouse Operations](../assets/moving/gallery-web.gif)

| Task | Use |
|---|---|
| several apps at one address, with one login | the gallery |
| an agent that already runs, beside other apps | the gallery, with [one file](#agent-that-already-runs) |
| one chat for one agent | [`ag-ui-kit serve`](index.md) |

---

## Start the Gallery

[odctl](https://jaehyeon.me/odctl/) starts the gallery in Docker, together with the services that the examples read. Docker has to run, and [Install odctl](../get-started/services-and-chat-server.md#install-odctl) describes the installation:

```bash
odctl up ag-ui-kit desflow-lite
```

Open `http://127.0.0.1:8091`, and log in as `user` with the password `password`. The list shows the three examples. [Use with odctl](use-with-odctl.md) describes this setup, and [Examples](../examples/index.md) lists messages to send.

**Give a login only to people who may run programs on this computer.** An app is code that runs in the container, or on the computer without Docker. The apps have separate packages and programs, but one app can read the files of another. On an address that other computers reach, the gallery does not start without a login.

<a id="data-of-the-examples"></a>

### Start It with Docker Compose

Save these two files in an empty folder. `gallery.yaml` holds the title and the users:

```yaml title="docs/snippets/gallery/gallery.yaml"
title: Apps of the Shop
idle_minutes: 30
users:
  user: password
  ann: another-password
```

```yaml title="docs/snippets/gallery/compose.yaml"
services:
  gallery:
    image: ghcr.io/jaehyeon-kim/ag-ui-kit:0.7.0
    command: ag-ui-kit gallery --config /run/gallery.yaml
    ports:
      - "127.0.0.1:8080:8080"
    volumes:
      - ./gallery.yaml:/run/gallery.yaml:ro
      - gallery:/data
    # Gives the container the address of this computer on Linux too
    extra_hosts:
      - "host.docker.internal:host-gateway"

volumes:
  gallery:
```

Change the passwords in `gallery.yaml`, and start the container:

```bash
docker compose up --detach --wait
```

This gallery is at `http://127.0.0.1:8080`. [Settings](settings.md#gallery) lists the fields of `gallery.yaml`, and [Login and HTTPS](login-and-https.md) opens the page to other computers.

The examples also need PostgreSQL and a [desflow](https://jaehyeon.me/desflow/) server, which `odctl up desflow-lite` starts. Until then, each example says which service does not answer. Save this file as `services.yaml` beside `compose.yaml`:

```yaml title="docs/snippets/gallery/services.yaml"
# Puts the gallery into the network of odctl, where the examples find their services
networks:
  default:
    name: odctl
    external: true
```

Then start the services, and the gallery with both files:

```bash
odctl up desflow-lite
docker compose --file compose.yaml --file services.yaml up --detach --wait
```

### Start It without Docker

The extra `gallery` adds the command. This gallery starts without the examples, and keeps the apps in the folder `gallery`:

=== "uv"

    ```bash
    uv tool install "ag-ui-kit[gallery]"
    ag-ui-kit gallery
    ```

=== "pip"

    ```bash
    pip install "ag-ui-kit[gallery]"
    ag-ui-kit gallery
    ```

It is at `http://127.0.0.1:8080`. On this address it needs no login. `ag-ui-kit gallery --config gallery.yaml` reads the title and the users from a file.

---

## App Format

An app is a folder with four files. This one has the name `invoices`, and answers questions about unpaid invoices. `app.yaml` describes the app:

```yaml title="docs/snippets/gallery/invoices/app.yaml"
title: Invoices
description: Answers questions about unpaid invoices
icon: 🧾
agent: agent.py
web: web.py
env:
  llm_model: <provider>:<model>  # such as anthropic:claude-sonnet-5-6
  llm_api_key:                   # for a model in the cloud
  currency: Australian dollars   # an entry that agent.py reads
gallery:
  url: http://127.0.0.1:8091
  user: user
  password: password
```

Write a provider and a model in place of `<provider>:<model>`, such as `ollama:qwen3.5:4b`. [Models and Keys](#models-and-keys) lists more. `agent.py` is the agent. It takes its settings from environment variables, which the gallery fills from `env`:

```python title="docs/snippets/gallery/invoices/agent.py"
"""An agent that knows the unpaid invoices of a shop."""

import os

import uvicorn
from pydantic_ai import Agent
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.routing import Route

agent = Agent(
    os.environ["LLM_MODEL"],
    instructions="You help the staff of a shop with its unpaid invoices. "
    f"The amounts are in {os.environ['CURRENCY']}.",
)


@agent.tool_plain
def unpaid_invoices() -> list[dict[str, str | int]]:
    """List the unpaid invoices, with the amount and the days they are late."""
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

`web.py` is the chat with this agent:

```python title="docs/snippets/gallery/invoices/web.py"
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

```text title="docs/snippets/gallery/invoices/requirements.txt"
ag-ui-kit[web]>=0.6.0
pydantic-ai-slim[ag-ui,openai,anthropic,google]>=2.84.0
uvicorn>=0.38.0
```

`app.yaml` has these fields. Only `title` is needed:

| Field | Default | What it is |
|---|---|---|
| `title` | none | the name in the list, at most 100 characters |
| `description` | none | a sentence below the title, at most 300 characters |
| `icon` | the first letter of the title | a picture in the folder, an emoji, or up to three letters |
| `agent` | `agent.py` | the program of the agent, or the address of [an agent that already runs](#agent-that-already-runs) |
| `web` | `web.py` | the program of the chat |
| `env` | none | the [settings of the programs](#settings-of-an-app) |
| `gallery` | none | `url`, `user` and `password` of the gallery, for the [upload](#upload-and-delete) |
| `logo`, `colors`, `dark_colors`, `headers` | none | the appearance and the headers of the chat that the gallery provides for [an agent that already runs](#agent-that-already-runs) |
| `data` | none | a program that loads the data. The gallery runs it for the examples only |

- **User:** the header `X-Forwarded-User` holds the name of the user who has logged in to the gallery. The gallery removes a header of this name that a visitor sends.
- **Files:** a program runs in the folder of its app and may write there, such as `conversations.db`.
- **Paths:** the app is served under `/apps/`, its name and a slash. NiceGUI adds this path to its own addresses. A program that writes an address itself adds the header `X-Forwarded-Prefix` before it.

---

## Settings of an App

Each entry of `env` becomes an environment variable of both programs, with its name in upper case. `currency` above is `CURRENCY` in `agent.py`. The gallery itself reads three entries, and passes them on too:

| Entry | Variable | What the gallery does with it |
|---|---|---|
| `llm_model` | `LLM_MODEL` | shows the model in the list, and takes the provider from it |
| `llm_api_key` | `LLM_API_KEY` | checks that a model in the cloud has a key, and sets the variable of its provider, such as `ANTHROPIC_API_KEY` |
| `llm_base_url` | `LLM_BASE_URL` | checks that Ollama answers there, and sets the variable of the provider, such as `OLLAMA_BASE_URL` |

Every other entry goes to the app as it is, such as `database_url` for the address of a database.

- **Values:** text, a number, `true` or `false`. An entry without a value is not passed on. A list or a section is refused.
- **Names:** letters, digits and `_`. The gallery refuses the names that it sets itself, `PATH`, and names that begin with `AG_UI_KIT_`.
- **Secrets:** the log of the gallery hides the value of an entry whose name holds `KEY`, `PASSWORD`, `SECRET`, `TOKEN` or `CREDENTIAL`, and a password in an address.

The gallery also sets these variables:

| Variable | What it holds | Who reads it |
|---|---|---|
| `AGENT_PORT` | the port of the agent, on `127.0.0.1` | `agent.py` |
| `AGENT_URL` | the address of the agent | `web.py` |
| `WEB_PORT` | the port of the chat, on `127.0.0.1` | `web.py` |
| `AG_UI_KIT_GALLERY` | `true` | a program that behaves differently in the gallery |
| `NICEGUI_STORAGE_PATH` | a folder of the app for the storage of NiceGUI | NiceGUI |

An app sees no other setting of the gallery.

---

## Models and Keys

`llm_model` names the provider and the model, and `llm_api_key` holds the key of this provider:

| `llm_model` | `llm_api_key` |
|---|---|
| `ollama:qwen3.5:4b` | none. The model needs `ollama pull qwen3.5:4b` |
| `anthropic:claude-sonnet-5-6` | the key of Anthropic |
| `openai:gpt-5.6-sol` | the key of OpenAI |
| `google:gemini-3.8-flash` | the key of Google |

The gallery reads the key from `app.yaml` only, and not from its own variables. When the key is missing, the app does not start, and its entry in the list says so.

**Keep an `app.yaml` with a key out of git.** Add the file to `.gitignore`, or remove the key before a commit.

- **Address of Ollama:** without `llm_base_url`, the image takes Ollama on the host. For another computer, write its address there, such as `http://192.168.1.20:11434/v1`. On Linux, Ollama has to [listen on more than `127.0.0.1`](docker.md#start-the-chat).
- **Another model or key:** change `app.yaml`, upload the folder again, and delete the first upload. [Use Another Model](../examples/index.md#use-another-model) shows this for an example.

---

## Upload and Delete

The command `ag-ui-kit apps` needs the extra `gallery`:

=== "uv"

    ```bash
    uv tool install "ag-ui-kit[gallery]"
    ```

=== "pip"

    ```bash
    pip install "ag-ui-kit[gallery]"
    ```

The field `gallery` of `app.yaml` names the gallery and its login. The values above are those of odctl. For the gallery of the Compose file, `url` is `http://127.0.0.1:8080`, and the login is one of `gallery.yaml`. Check the folder, and then upload it:

```bash
ag-ui-kit apps check invoices
ag-ui-kit apps upload invoices
```

`check` finds a wrong field or a missing file without starting the app. `upload` waits until the packages are installed, and prints the address of the app. Open it, and click "Which invoices are late?".

The commands `list` and `delete` read no `app.yaml`, so options and variables name the gallery:

```bash
export AG_UI_KIT_GALLERY_URL=http://127.0.0.1:8091
export AG_UI_KIT_PASSWORD='password'
ag-ui-kit apps list
ag-ui-kit apps delete invoices
```

In the browser, the button **Upload** takes a zip file of the folder, and each uploaded app has a button that deletes it.

- **What is uploaded:** the whole folder without `.env`, `.git`, `.venv` and similar files. The field `gallery` is left out, so the app does not get the login.
- **Name:** the gallery makes it from the title, in small letters with hyphens. A second upload of the same title gets the next number, such as `invoices-2`, and both stay.
- **Packages:** uv installs `requirements.txt` into an environment of the app, from PyPI. A folder `wheels` in the app takes the place of PyPI, for a gallery without internet. The wheels have to fit Linux and the processor of the container.
- **Delete:** removes the code, the packages and the conversations of the app. Tables that it made in a database stay.
- **Limits:** a zip file has at most 200 MB, 1 GB when it is unpacked, and 10,000 files.
- **Upgrade:** the volume keeps the apps when the container is replaced. After a change of the Python version, the gallery installs their packages again.

---

## Agent That Already Runs

An agent that runs elsewhere needs only an `app.yaml` with its address. The gallery provides the same chat as [`ag-ui-kit serve`](index.md) and installs nothing. Save this file in a folder `order-assistant`:

```yaml title="docs/snippets/gallery/order-assistant/app.yaml"
title: Order Assistant
description: Answers questions about the orders of a shop
icon: 📦
agent: http://host.docker.internal:8000/
colors:
  primary: "#0f766e"
headers:
  Authorization: Bearer my-token
gallery:
  url: http://127.0.0.1:8091
  user: user
  password: password
```

`agent` is the address as the gallery reaches it:

| Where the agent runs | Address |
|---|---|
| on this computer, and the gallery in Docker | `http://host.docker.internal:8000/` |
| in a container of the same Docker network | `http://my-agent:8000/`, with the name of the container |
| on this computer, and the gallery without Docker | `http://127.0.0.1:8000/` |

The agent of [First Chat](../get-started/first-chat.md) can serve as a test. Upload the folder, and open Order Assistant in the list:

```bash
ag-ui-kit apps upload order-assistant
```

These fields are for this chat, and each is optional:

| Field | What it is |
|---|---|
| `logo` | a picture in the folder, before the title of the chat |
| `colors`, `dark_colors` | colours by role in the light and the dark mode, such as `primary`. [`web.Colors`](../reference/api/web.md#ag_ui_kit.web.Colors) lists the roles. Quotes stand around a colour, because `#` begins a comment |
| `headers` | what each request to the agent carries, such as a token. No page and no log shows the values |

- **Conversations:** they are in the folder of the app, so a delete removes them.
- **Settings of the agent:** `env` has no effect on a program that already runs, so the gallery refuses it here.
- **Chat with cards:** add a `web.py` and a `requirements.txt` to the folder. The app then has its own chat, and `web.py` sets its appearance and the headers.
- **Linux:** a container cannot reach a program that listens on `127.0.0.1` of the host. [Connect to an Agent](docker.md#connect-to-an-agent) names the address on which the agent has to listen.
- **Without an upload:** the variable `AG_UI_KIT_AGENT` of the gallery puts one agent into the list. [Settings](settings.md#gallery) describes it.

---

## Status of an App

| Status | What it means |
|---|---|
| Installing | uv installs the packages |
| Ready | the app starts when a user opens it |
| Starting | the programs start, or the data of an example is loading |
| Running | the app answers |
| Failed | the entry gives the reason and the last lines of the log |

- **Stop:** after 15 minutes without an open page and without a run of the agent, the app stops. `idle_minutes` in [`gallery.yaml`](settings.md#gallery) changes this. The gallery does not see the runs of an agent at another address, so an app with one stops after an hour without a page.
- **Crash:** an app that ends by itself starts again, three times at most.
- **Examples:** the gallery loads their data when it starts, which takes a few seconds, with dates that end today or yesterday. This discards the changes made in an example. While a service does not answer, the gallery tries again every five seconds.
- **Memory:** a running example takes about 250 MB, and the gallery about 120 MB.

---

## Full Files

The files of Docker Compose, the settings of the gallery, and the files of the two apps. The second `app.yaml` belongs to `order-assistant`:

??? example "gallery.yaml"

    ```yaml title="docs/snippets/gallery/gallery.yaml"
    title: Apps of the Shop
    idle_minutes: 30
    users:
      user: password
      ann: another-password
    ```

??? example "compose.yaml"

    ```yaml title="docs/snippets/gallery/compose.yaml"
    services:
      gallery:
        image: ghcr.io/jaehyeon-kim/ag-ui-kit:0.7.0
        command: ag-ui-kit gallery --config /run/gallery.yaml
        ports:
          - "127.0.0.1:8080:8080"
        volumes:
          - ./gallery.yaml:/run/gallery.yaml:ro
          - gallery:/data
        # Gives the container the address of this computer on Linux too
        extra_hosts:
          - "host.docker.internal:host-gateway"

    volumes:
      gallery:
    ```

??? example "services.yaml"

    ```yaml title="docs/snippets/gallery/services.yaml"
    # Puts the gallery into the network of odctl, where the examples find their services
    networks:
      default:
        name: odctl
        external: true
    ```

??? example "app.yaml"

    ```yaml title="docs/snippets/gallery/invoices/app.yaml"
    title: Invoices
    description: Answers questions about unpaid invoices
    icon: 🧾
    agent: agent.py
    web: web.py
    env:
      llm_model: <provider>:<model>  # such as anthropic:claude-sonnet-5-6
      llm_api_key:                   # for a model in the cloud
      currency: Australian dollars   # an entry that agent.py reads
    gallery:
      url: http://127.0.0.1:8091
      user: user
      password: password
    ```

??? example "agent.py"

    ```python title="docs/snippets/gallery/invoices/agent.py"
    """An agent that knows the unpaid invoices of a shop."""

    import os

    import uvicorn
    from pydantic_ai import Agent
    from pydantic_ai.ui.ag_ui import AGUIAdapter
    from starlette.applications import Starlette
    from starlette.routing import Route

    agent = Agent(
        os.environ["LLM_MODEL"],
        instructions="You help the staff of a shop with its unpaid invoices. "
        f"The amounts are in {os.environ['CURRENCY']}.",
    )


    @agent.tool_plain
    def unpaid_invoices() -> list[dict[str, str | int]]:
        """List the unpaid invoices, with the amount and the days they are late."""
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

??? example "web.py"

    ```python title="docs/snippets/gallery/invoices/web.py"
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

??? example "requirements.txt"

    ```text title="docs/snippets/gallery/invoices/requirements.txt"
    ag-ui-kit[web]>=0.6.0
    pydantic-ai-slim[ag-ui,openai,anthropic,google]>=2.84.0
    uvicorn>=0.38.0
    ```

??? example "app.yaml"

    ```yaml title="docs/snippets/gallery/order-assistant/app.yaml"
    title: Order Assistant
    description: Answers questions about the orders of a shop
    icon: 📦
    agent: http://host.docker.internal:8000/
    colors:
      primary: "#0f766e"
    headers:
      Authorization: Bearer my-token
    gallery:
      url: http://127.0.0.1:8091
      user: user
      password: password
    ```
