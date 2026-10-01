# ag-ui-kit

AG-UI front ends for Python. ag-ui-kit lets you build an interface to any agent that speaks [AG-UI](https://docs.ag-ui.com/), such as a Strands, LangGraph or CrewAI agent, without writing React. It aims at the open-source front-end features of CopilotKit, in Python: streamed chat, tool calls shown as they run, generative UI drawn from the agent's state, and approval before an action.

ag-ui-kit is an independent community project built on the AG-UI protocol. It is not part of AG-UI or CopilotKit.

It is at an early stage: the packages below hold only their skeletons so far.

## Packages

| Package | What it is |
|---|---|
| [`ag-ui-kit`](packages/ag-ui-kit) | the framework-free core: it talks to an AG-UI agent and keeps the run's messages, tool calls and state. The `cli` extra adds the `ag-ui` command line |
| [`ag-ui-kit-nicegui`](packages/ag-ui-kit-nicegui) | the browser front end, built with NiceGUI |
| [`ag-ui-kit-textual`](packages/ag-ui-kit-textual) | the terminal front end, built with Textual |

The front ends are separate packages, so a terminal user does not install NiceGUI, and a web user does not install Textual.

## Development

The three packages are one [uv](https://docs.astral.sh/uv/) workspace. One command installs them all, with the development tools:

```bash
uv sync --all-packages
uv run pytest
uvx pre-commit run --all-files
```

## Licence

MIT. See [LICENSE](LICENSE).
