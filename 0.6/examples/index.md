# Examples

An example is a complete application, with an agent built with [Pydantic AI](https://pydantic.dev/docs/ai/), a web page and a chat in the terminal. Each of the three shows ag-ui-kit in another domain. Together they use every [widget](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/index.md).

| Example                                                                                             | Who uses it                        | A message to send            | What it shows                                                                          |
| --------------------------------------------------------------------------------------------------- | ---------------------------------- | ---------------------------- | -------------------------------------------------------------------------------------- |
| [Support Desk](https://jaehyeon.me/ag-ui-kit/latest/examples/support-desk/index.md)                 | the customer of an online shop     | "Where is my order?"         | a login, a chat in the corner of a page, confirmations, forms and photos               |
| [Warehouse Operations](https://jaehyeon.me/ag-ui-kit/latest/examples/warehouse-operations/index.md) | the manager of a warehouse         | "Would a third packer help?" | two agents, runs of a simulation with their progress, and charts from the shared state |
| [Delivery Dispatch](https://jaehyeon.me/ag-ui-kit/latest/examples/delivery-dispatch/index.md)       | the dispatcher of five parcel vans | "Which deliveries are late?" | a map, times and routes that change after an approval, sound and film                  |

The data of each example comes from a [desflow](https://jaehyeon.me/desflow/) simulation, which writes it to PostgreSQL. [odctl](https://jaehyeon.me/odctl/) starts both in Docker, with the profile `desflow-lite`.

______________________________________________________________________

## Files of an Example

Each example is a folder in [`examples`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/v0.6.0/examples). These files are in all of them:

| File                    | What it holds                                                                                    |
| ----------------------- | ------------------------------------------------------------------------------------------------ |
| `agent.py`              | the agent and its endpoint at `http://127.0.0.1:8000`                                            |
| `model.py`              | the language model that `LLM_MODEL` names                                                        |
| `cards.py`              | the card functions for its results and its state                                                 |
| `database.py`           | the queries to PostgreSQL                                                                        |
| `load.py`               | the start of the simulation, with dates that end today or yesterday                              |
| `web.py`, `terminal.py` | the page and the terminal chat, with these cards                                                 |
| a `.yaml` file          | the simulation that fills the database                                                           |
| `requirements.txt`      | the packages of the example                                                                      |
| `app.yaml`, `icon.svg`  | the title, the programs, the variables and the icon of the example, for the gallery of ag-ui-kit |

______________________________________________________________________

## Run an Example

`ag-ui-kit examples list` lists the examples, and `ag-ui-kit examples get` downloads one in the version that is installed. Its folder needs nothing else of ag-ui-kit than the package, and `requirements.txt` names it. Docker has to run, and step 5 names [a language model](#use-a-language-model). These commands start the Support Desk:

```bash
# 1. Install ag-ui-kit in a virtual environment
uv venv
source .venv/bin/activate
uv pip install ag-ui-kit

# 2. Download the example, and install what it needs
ag-ui-kit examples get support-desk
cd support-desk
uv pip install -r requirements.txt

# 3. Start the desflow server and PostgreSQL
odctl up desflow-lite

# 4. Load the data of the example
python load.py

# 5. Choose the language model, and start the agent
export LLM_MODEL=ollama:qwen3.5:4b
python agent.py
```

```bash
# 1. Install ag-ui-kit in a virtual environment
python -m venv .venv
source .venv/bin/activate
pip install ag-ui-kit

# 2. Download the example, and install what it needs
ag-ui-kit examples get support-desk
cd support-desk
pip install -r requirements.txt

# 3. Start the desflow server and PostgreSQL
odctl up desflow-lite

# 4. Load the data of the example
python load.py

# 5. Choose the language model, and start the agent
export LLM_MODEL=ollama:qwen3.5:4b
python agent.py
```

On Windows, `.venv\Scripts\activate` takes the place of `source .venv/bin/activate`.

Then open one of the chats in a second terminal. The web page is at `http://127.0.0.1:8080`:

```bash
source .venv/bin/activate
cd support-desk
python web.py       # in the browser
python terminal.py  # in the terminal
```

- **Another example:** only the name in step 2 differs. `ag-ui-kit examples get` prints the commands of the example that it downloads.
- **First data again:** `python load.py` takes back what an example has changed, and moves its data to the present day.
- **Two examples:** all of them use the ports 8000 and 8080. For the second one, set `AGENT_PORT=8001`, `WEB_PORT=8081` and `AGENT_URL=http://127.0.0.1:8001` in both terminals. They can share the desflow server and PostgreSQL.
- **End:** `odctl down --all` stops the services and removes their containers, with the data in them.

______________________________________________________________________

## Use a Language Model

Each example works with a model on the same computer or in the cloud. The variable `LLM_MODEL` names the provider and the model:

| Provider                                        | `LLM_MODEL`                      | What it needs                        |
| ----------------------------------------------- | -------------------------------- | ------------------------------------ |
| [Ollama](https://ollama.com/), on this computer | `ollama:qwen3.5:4b`, the default | `ollama pull qwen3.5:4b`, and no key |
| Anthropic                                       | `anthropic:claude-sonnet-5-6`    | the key in `ANTHROPIC_API_KEY`       |
| OpenAI                                          | `openai:gpt-5.6-sol`             | the key in `OPENAI_API_KEY`          |
| Google                                          | `google:gemini-3.8-flash`        | the key in `GOOGLE_API_KEY`          |

A model in the cloud needs the key of its provider, in the terminal that starts the agent:

```bash
export LLM_MODEL=anthropic:claude-sonnet-5-6
export ANTHROPIC_API_KEY="the key"
python agent.py
```

In PowerShell, `$env:LLM_MODEL = "anthropic:claude-sonnet-5-6"` takes the place of `export`. When Ollama is not at `http://127.0.0.1:11434/v1`, `OLLAMA_BASE_URL` holds its address.

The model has to call tools, and for the photos of the Support Desk it also has to read pictures. The four models of the table do both. Pydantic AI has [more providers](https://pydantic.dev/docs/ai/models/overview/), and each needs its own package beside those in `requirements.txt`.
