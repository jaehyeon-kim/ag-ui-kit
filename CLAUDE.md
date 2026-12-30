# ag-ui-kit

A Python package that puts any AG-UI agent on the web, with NiceGUI, and in the terminal, with Textual: a chat, cards for tool results and shared state, front-end tools and approvals. It also gives AI coding assistants an MCP server and a skill.

`CONTRIBUTING.md` holds the set-up, the test commands, the rules for code and docs, how to add a widget or a channel, and the release steps. `ARCHITECTURE.md` holds the code map and which module may import which. Read both before a change. This file holds only what applies to an agent.

## Running the Tests

- Always pass `--all-extras` to `uv sync` and `uv run`. A plain `uv sync` removes the extras from the environment.
- Run `tests/unit tests/terminal tests/conformance` in full once before a push or a pull request, not after each step. While fixing, run only the failed tests and the tests of the files you changed.
- Run `tests/random` and `tests/browser` once before a push too, each in a run of its own. `tests/browser` opens Google Chrome without a window.
- Run the full `tests/docs` only before a merge or a release, and the strict build at most once per commit.
- No test calls a real model, Docker or the network. Use `ScriptedAgent` for an interface and `FunctionModel` for an agent.

## Git

- Commit or push only when asked. Do not create branches unless asked.
- Never merge a bot pull request on GitHub, because a merge adds the bot to the contributors list. Copy its changed files from its branch into a commit by the owner, and close the pull request with a comment that names that commit.
