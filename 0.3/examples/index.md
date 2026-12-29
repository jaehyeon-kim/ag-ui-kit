# Examples

Four complete agents, built with [Pydantic AI](https://pydantic.dev/docs/ai/). Each has its agent, its cards and a chat for the browser and for the terminal.

| Example                                                                                             | A question to ask                                                                       | Agents                              | Must run                  |
| --------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- | ----------------------------------- | ------------------------- |
| [Shop Assistant](https://jaehyeon.me/ag-ui-kit/latest/examples/shop-assistant/index.md)             | "Which orders are late? Cancel order 1042."                                             | one, with tools in Python           | nothing else              |
| [Simulation Agent](https://jaehyeon.me/ag-ui-kit/latest/examples/simulation-agent/index.md)         | "How long does an order wait with 2, 3 and 4 packers?"                                  | one, on `desflow mcp`               | desflow                   |
| [Local Services Agent](https://jaehyeon.me/ag-ui-kit/latest/examples/local-services-agent/index.md) | "Is Kafka running? Start it if not."                                                    | one, on `odctl mcp`                 | odctl and Docker          |
| [Shop Operations](https://jaehyeon.me/ag-ui-kit/latest/examples/shop-operations/index.md)           | "Send an hour of orders with 3 packers to Kafka, and start Kafka if it is not running." | three: a coordinator and two others | desflow, odctl and Docker |

## Files of an Example

Each example is a folder in [`examples`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/v0.3.0/examples):

- `agent.py` holds the agent and its endpoint.
- `cards.py` turns results and state into cards.
- `web.py` and `terminal.py` open the chat with these cards.
- `scripted.py` holds the answers of the scripted model.

## Run an Example

Install the environment of the repository, start the agent, then open the chat in a second terminal:

```bash
git clone https://github.com/jaehyeon-kim/ag-ui-kit
cd ag-ui-kit
uv sync --all-extras
uv run --all-extras python -m examples.shop_assistant.agent
```

```bash
uv run --all-extras python -m examples.shop_assistant.web
# or
uv run --all-extras python -m examples.shop_assistant.terminal
```

## Use a Language Model

An example answers from a script, so it runs without a model and a key. The tools run for real: only the choice of the tools and the words is fixed. With two variables set, the same agent runs on a local [Ollama](https://ollama.com/) model:

```bash
export OLLAMA_MODEL=qwen3:4b-instruct
export OLLAMA_BASE_URL=http://127.0.0.1:11434/v1
uv run --all-extras python -m examples.shop_assistant.agent
```
