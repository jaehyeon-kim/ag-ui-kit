# Examples

An example is a complete application, with an agent built with [Pydantic AI](https://pydantic.dev/docs/ai/), a web page and a chat in the terminal. Each of the three shows ag-ui-kit in another domain. Together they use every [widget](../components/widgets/index.md).

| Example | Who uses it | A message to send | What it shows |
|---|---|---|---|
| [Support Desk](support-desk.md) | the customer of an online shop | "Where is my order?" | a chat in the corner of a page, confirmations, forms and photos |
| [Warehouse Operations](warehouse-operations.md) | the manager of a warehouse | "Would a third packer help?" | two agents, runs of a simulation with their progress, and charts from the shared state |
| [Delivery Dispatch](delivery-dispatch.md) | the dispatcher of five parcel vans | "Which deliveries are late?" | a map, times and routes that change after an approval, sound and film |

The three are in the [gallery](../server/gallery.md) of ag-ui-kit, which opens each with one click. [odctl](https://jaehyeon.me/odctl/) starts the gallery in Docker, together with PostgreSQL and the [desflow](https://jaehyeon.me/desflow/) server that simulates the data.

---

## Run an Example

This needs Docker, [Ollama](https://ollama.com/) on this computer, and odctl 1.17.0 or later. Install odctl once:

=== "uv"

    ```bash
    uv tool install odctl
    ```

=== "pip"

    ```bash
    pip install odctl
    ```

Download the model of the examples, which needs no key, and start the gallery with its services:

```bash
ollama pull qwen3.5:4b
odctl up ag-ui-kit desflow-lite
```

1. Open `http://127.0.0.1:8091`, and log in as `user` with the password `password`. The list shows the three examples. Each has the status Starting at first, and then Ready.
2. Click an example, such as Support Desk. Its page opens after a few seconds.
3. Open the chat with the round button in the corner of the page. The other two examples show their chat at once.
4. Send a message, such as "Where is my order?". The first answer takes longer, because Ollama loads the model.

- **Reset the data:** `odctl recreate ag-ui-kit` restarts the gallery, discards the changes made in the examples and loads their data again with current dates.
- **Ollama on Linux:** a container reaches it only when it listens on an address other than `127.0.0.1`. Start it with `OLLAMA_HOST=0.0.0.0:11434 ollama serve`, and block access from other computers with a firewall.
- **Stop:** `odctl down --all` stops the gallery, the services and every other profile of odctl, and removes the data in them.

---

<a id="use-a-language-model"></a>

## Use Another Model

An example of the gallery always uses `qwen3.5:4b`. For another model, download the folder of the example, change its `app.yaml`, and upload it as an app. Install the command, and download the example:

=== "uv"

    ```bash
    uv tool install "ag-ui-kit[gallery]"
    ag-ui-kit examples get support-desk
    ```

=== "pip"

    ```bash
    pip install "ag-ui-kit[gallery]"
    ag-ui-kit examples get support-desk
    ```

Open `support-desk/app.yaml`. Under `env`, write the provider and the model in `llm_model`, and the key of the provider in `llm_api_key`:

| Provider | `llm_model` | `llm_api_key` |
|---|---|---|
| [Ollama](https://ollama.com/) | `ollama:` and the name of a model that `ollama pull` has downloaded | none |
| Anthropic | `anthropic:claude-sonnet-5-6` | the key of Anthropic |
| OpenAI | `openai:gpt-5.6-sol` | the key of OpenAI |
| Google | `google:gemini-3.8-flash` | the key of Google |

Then upload the folder. The file already holds the address and the login of the gallery that odctl starts:

```bash
ag-ui-kit apps upload support-desk
```

The list has a second Support Desk, under Custom Apps. Both use the same data in PostgreSQL. The button on its entry removes it.

- **Key:** an `app.yaml` with a key does not belong in git.
- **What the model has to do:** call tools, and for the photos of the Support Desk also read pictures. The models of the table for Anthropic, OpenAI and Google do both, and so does `qwen3.5:4b`.
- **More providers:** Pydantic AI has [others](https://pydantic.dev/docs/ai/models/overview/). Each needs its own package in `requirements.txt` of the example.

---

## Files of an Example

Each example is a folder in [`examples`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples), and its page shows every file. These are in all of them:

| File | What it holds |
|---|---|
| `app.yaml`, `icon.svg` | the title, the programs, the settings and the icon of the example, for the gallery |
| `agent.py` | the agent and its endpoint |
| `model.py` | the language model that `LLM_MODEL` names |
| `cards.py` | the card functions for its results and its state |
| `database.py` | the queries to PostgreSQL |
| `load.py` | the start of the simulation, with dates that end today or yesterday |
| `web.py`, `terminal.py` | the page and the terminal chat, with these cards |
| a `.yaml` file | the simulation that fills the database |
| `requirements.txt` | the packages of the example |

To change the code of an example, or to open its chat in the terminal, [run it without the gallery](run-without-the-gallery.md).
