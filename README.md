# ag-ui-kit

AG-UI front ends for Python. ag-ui-kit lets you build an interface to any agent that speaks [AG-UI](https://docs.ag-ui.com/), such as a Strands, LangGraph or CrewAI agent, without writing React. It aims at the features of CopilotKit, in Python: streamed chat, tool calls shown as they run, generative UI drawn from the agent's state, and approval before an action. An optional server adds what CopilotKit sells as a hosted service, built with open-source tools: conversations a user can come back to, memories about a user, and usage counts.

ag-ui-kit is an independent community project built on the AG-UI protocol. It is not part of AG-UI or CopilotKit.

It is at an early stage: the packages below hold only their skeletons so far.

## Packages

- **[`ag-ui-kit`](packages/ag-ui-kit)**: the framework-free core. It talks to an AG-UI agent and keeps the run's messages, tool calls and state. The `cli` extra adds the `ag-ui` command line.
- **[`ag-ui-kit-nicegui`](packages/ag-ui-kit-nicegui)**: the browser front end, built with [NiceGUI](https://nicegui.io/).
- **[`ag-ui-kit-textual`](packages/ag-ui-kit-textual)**: the terminal front end, built with [Textual](https://textual.textualize.io/).
- **[`ag-ui-kit-server`](packages/ag-ui-kit-server)**: an optional server between the front ends and the agent. It keeps each conversation so a user can come back to it, remembers facts about a user, and counts usage. A live chat does not need it.

The front ends are separate packages, so a terminal user does not install NiceGUI, and a web user does not install Textual. None of them is on PyPI yet.

## Development

The four packages live in one [uv](https://docs.astral.sh/uv/) workspace, so a change to the core and the matching change to a front end are made and tested together. To work on them, clone the repository and install every package with the development tools:

```bash
git clone https://github.com/jaehyeon-kim/ag-ui-kit.git
cd ag-ui-kit
uv sync --all-packages
```

Then run the tests and the checks that CI runs:

```bash
uv run pytest                       # the tests of all four packages
uvx pre-commit run --all-files      # formatting, linting and type checks
```

## Licence

ag-ui-kit is released under the MIT Licence. See [LICENSE](LICENSE) for the full text.
