# Evaluation of the Skill

Four requests that a user would make, in the layout that `claude plugin eval` reads. A run starts paid model sessions, so it is made once before a release that changes the instructions, and never in CI. The skill does not ship this folder.

| Case | What it asks |
|---|---|
| `agent-on-the-web` | put an existing Pydantic AI agent in the browser |
| `agent-in-the-terminal` | put it in the terminal |
| `result-as-a-card` | show a tool's result as a card, with a test |
| `broken-endpoint` | repair an endpoint whose stream breaks a rule |

## Run It

1. Build the wheel with `uv build --wheel`.
2. Copy `plugin/` to an empty folder outside the repository, and copy the four cases into its `evals/`.
3. Copy a Python that uv manages into `evals/py`, and install the wheel in it with `uv pip install --python evals/py/bin/python3.12 --break-system-packages "<wheel>[all]" "pydantic-ai-slim[ag-ui]" uvicorn pytest pytest-asyncio`. Each run gets a copy, because it cannot reach the home folder or the network.
4. Run every case three times on Haiku, from the copied folder:

   ```bash
   claude plugin eval . --scaffold --keep-temp --model haiku --runs 3 --no-publish --allow-tools Bash Write Edit
   ```

Read the files of each run that fails before you change the skill. A mistake in one run of three can be chance.
