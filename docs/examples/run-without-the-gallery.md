# Run Without the Gallery

This page downloads an example and runs its programs one by one, to change the code or to open the chat in the terminal. The steps are the same for all three. They show Support Desk, and [the table](#names-and-settings) has what differs for the others. To try an example without changes, [Run an Example](index.md#run-an-example) is shorter.

It needs Docker, Python 3.11 or later, and a model. With [Ollama](https://ollama.com/), `ollama pull qwen3.5:4b` downloads one that needs no key.

---

## Install the Example

`ag-ui-kit examples get` downloads the example in the version of the installed package. `requirements.txt` names its packages, and odctl is one of them:

=== "uv"

    ```bash
    uv venv
    source .venv/bin/activate
    uv pip install ag-ui-kit
    ag-ui-kit examples get support-desk
    cd support-desk
    uv pip install -r requirements.txt
    ```

=== "pip"

    ```bash
    python -m venv .venv
    source .venv/bin/activate
    pip install ag-ui-kit
    ag-ui-kit examples get support-desk
    cd support-desk
    pip install -r requirements.txt
    ```

On Windows, `.venv\Scripts\activate` takes the place of `source .venv/bin/activate`.

---

## Load the Data

Start the desflow server and PostgreSQL, and load the data:

```bash
odctl up desflow-lite
python load.py
```

`load.py` uploads the simulation of the example to the desflow server. Support Desk and Delivery Dispatch also run it there, and `load.py` waits until the data is in PostgreSQL. The page of the server at `http://127.0.0.1:8090` shows each run, with the login `user` and `password`.

A second `python load.py` takes back what the example has changed, and moves the data to the present day.

---

## Start the Agent

`LLM_MODEL` names the provider and the model. `agent.py` reads this variable and not `app.yaml`, which is for the gallery:

```bash
export LLM_MODEL=ollama:qwen3.5:4b
python agent.py
```

The agent waits at `http://127.0.0.1:8000`. A model in the cloud needs the key of its provider in the same terminal:

| Provider | `LLM_MODEL` | Variable with the key |
|---|---|---|
| Ollama, on this computer | `ollama:qwen3.5:4b` | none |
| Anthropic | `anthropic:claude-sonnet-5-6` | `ANTHROPIC_API_KEY` |
| OpenAI | `openai:gpt-5.6-sol` | `OPENAI_API_KEY` |
| Google | `google:gemini-3.8-flash` | `GOOGLE_API_KEY` |

In PowerShell, `$env:LLM_MODEL = "ollama:qwen3.5:4b"` takes the place of `export`. When Ollama is not at `http://127.0.0.1:11434/v1`, `OLLAMA_BASE_URL` holds its address.

---

## Open the Chat

Open a second terminal in the folder where the first one began, and start one of the two chats:

```bash
source .venv/bin/activate
cd support-desk
python web.py       # in the browser
python terminal.py  # in the terminal
```

The web page is at `http://127.0.0.1:8080`. Support Desk asks for a login there, which is `user` and `password`.

Send "Where is my order?". The table comes from the database, and the model chooses its own words for the last lines:

```text
┃ Where is my order?

✓ Look up your orders

    On the way to you

    Item          Ordered     Status
    ──────────────────────────────────────
    Linen shirt   Wed 9 Dec   being packed
    Linen shirt   Tue 8 Dec   late

  Your linen shirt has left the shop, but it is late. I am sorry about
  the wait.
```

The dates depend on the day on which `load.py` has run.

---

## Change the Code

Each program reads its files when it starts. After a change, stop it with Ctrl+C, and start it again:

| Change | File | Start again |
|---|---|---|
| the instructions or a tool of the agent | `agent.py` | `python agent.py` |
| a card | `cards.py` | `python web.py` or `python terminal.py` |
| the page | `web.py` | `python web.py` |
| the simulated data | the `.yaml` file of the table below | `python load.py` |

The changed example also runs in the gallery. [Use Another Model](index.md#use-another-model) shows how to upload its folder.

---

## Names and Settings

| | Support Desk | Warehouse Operations | Delivery Dispatch |
|---|---|---|---|
| Name for `examples get`, and its folder | `support-desk` | `warehouse-operations` | `delivery-dispatch` |
| A message to send | "Where is my order?" | "Would a third packer help?" | "Which deliveries are late?" |
| Login of the page | `user` and `password` | none | none |
| Simulated data | `shop.yaml` | `warehouse.yaml` | `dispatch.yaml` |
| Address of PostgreSQL | `SUPPORT_DESK_DB` | `WAREHOUSE_DB` | `DISPATCH_DB` |

The programs read these variables. Each has a default that fits the steps above:

| Variable | What it sets |
|---|---|
| the address of PostgreSQL in the table above | another database, such as `postgresql://user:password@127.0.0.1:5432/odctl` |
| `DESFLOW_URL`, `DESFLOW_USER`, `DESFLOW_PASSWORD` | another desflow server and its login |
| `AGENT_PORT`, `WEB_PORT`, `AGENT_URL` | the port of the agent, the port of the page, and the address where the chats find the agent |
| `SUPPORT_DESK_USER`, `SUPPORT_DESK_PASSWORD` | the login of Support Desk |
| `SUPPORT_DESK_CUSTOMER` | the email address of another customer of Support Desk |
| `STORAGE_SECRET` | any long text, which keeps a login of Support Desk over a restart of its page |

- **Two examples at a time:** for the second one, set `AGENT_PORT=8001`, `WEB_PORT=8081` and `AGENT_URL=http://127.0.0.1:8001` in both terminals. They share the desflow server and PostgreSQL.
- **End:** Ctrl+C stops each program, and `odctl down --all` the services with the data in them.
