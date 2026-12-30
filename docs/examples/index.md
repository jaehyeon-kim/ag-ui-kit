# Examples

The repository holds five complete agents, built with [Pydantic AI](https://pydantic.dev/docs/ai/). Each has an agent with an AG-UI endpoint, its card functions, and a chat for the browser and for the terminal.

| Example | Message to send | Agents | Needs |
|---|---|---|---|
| [Shop Assistant](shop-assistant.md) | "Which orders are late? Cancel order 1042." | one, with tools in Python | nothing else |
| [Simulation Agent](simulation-agent.md) | "How long does an order wait with 2, 3 and 4 packers?" | one, on `desflow mcp` | desflow |
| [Local Services Agent](local-services-agent.md) | "Is Kafka running? Start it if not." | one, on `odctl mcp` | odctl and Docker |
| [Shop Operations](shop-operations.md) | "Send an hour of orders with 3 packers to Kafka, and start Kafka if it is not running." | three: a coordinator and two others | desflow, odctl and Docker |
| [Support Desk](support-desk.md) | "Which orders are late?" | one, on a PostgreSQL database | desflow, odctl, Docker and Ollama |

---

## Files of an Example

Each example is a folder in [`examples`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples):

| File | What it holds |
|---|---|
| `agent.py` | the agent and its endpoint at `http://127.0.0.1:8000` |
| `cards.py` | the card functions for its results and its state |
| `web.py`, `terminal.py` | the chat with these cards |
| `scripted.py` | the answers of the scripted model |

The [Support Desk](support-desk.md) has more files, which its page describes.

---

## Run an Example

Install the environment of the repository, and start the agent:

```bash
git clone https://github.com/jaehyeon-kim/ag-ui-kit
cd ag-ui-kit
uv sync --all-extras
uv run --all-extras python -m examples.shop_assistant.agent
```

Then open one of the chats in a second terminal:

```bash
uv run --all-extras python -m examples.shop_assistant.web
uv run --all-extras python -m examples.shop_assistant.terminal
```

---

## Use a Language Model

By default a script plays the model of the first four examples, so they run without a model and a key. Only the choice of the tools and the words are fixed, and the tools run for real. The Support Desk uses Ollama from the start, and [another provider](support-desk.md#language-model) when its name is set.

With two variables set, the agent of one of the four uses a local [Ollama](https://ollama.com/) model:

```bash
export OLLAMA_MODEL=qwen3:4b-instruct
export OLLAMA_BASE_URL=http://127.0.0.1:11434/v1
uv run --all-extras python -m examples.shop_assistant.agent
```
