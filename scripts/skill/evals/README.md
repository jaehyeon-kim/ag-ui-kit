# Evaluation of the Skill

Eight requests that a user would make, in the layout that `claude plugin eval` reads. A run starts paid model sessions, so it is made once before a release that changes the instructions, and never in CI. The skill does not ship this folder.

| Case | What it asks |
|---|---|
| `agent-on-the-web` | put an existing Pydantic AI agent in the browser |
| `agent-in-the-terminal` | put it in the terminal |
| `result-as-a-card` | show a tool's result as a card, with a test |
| `report-and-form` | show figures, a chart and a form that checks its boxes, with a test |
| `function-behind-a-card` | let a card of the agent call two Python functions, one of them only from a button |
| `question-from-a-script` | ask the agent one question in a scheduled job, and pass on its failures |
| `app-for-the-gallery` | make a folder of an agent that the gallery takes, and give the command for the upload |
| `broken-endpoint` | repair an endpoint whose stream breaks a rule |

## Run It

1. Build the wheel with `uv build --wheel`.
2. Copy `plugin/` to an empty folder outside the repository, and copy the eight cases into its `evals/`.
3. Copy a Python that uv manages into `evals/py`, and install the wheel in it with `uv pip install --python evals/py/bin/python3.12 --break-system-packages "<wheel>[all]" "pydantic-ai-slim[ag-ui]" uvicorn pytest pytest-asyncio`. Each run gets a copy, because it cannot reach the home folder or the network.
4. Run every case three times on Haiku, from the copied folder:

   ```bash
   claude plugin eval . --scaffold --keep-temp --model haiku --runs 3 --no-publish --allow-tools Bash Write Edit
   ```

Read the files of each run that fails before you change the skill. A mistake in one run of three can be chance.

## Measure the Widget Catalog

[`../catalog/requests.json`](../catalog/requests.json) holds 40 requests for a card, and [`../catalog/measure.py`](../catalog/measure.py) sends each to a model with two forms of the catalog. The form `separate` has the seven charts of ag-ui-kit, and `single` has one `Chart` whose `kind` names the chart. It is measured when the catalog changes, before the release:

```bash
uv run --all-extras python scripts/skill/catalog/measure.py ask <folder> --model haiku --runs 3
uv run --all-extras python scripts/skill/catalog/measure.py score <folder>
```

The first command starts 240 paid model sessions with `claude`, and goes on where it stopped when you run it again. The second one costs nothing. It counts the answers that the chat draws, those with the fitting chart and those that hold every number, and names each answer that fails. `measure.py show single` prints the instructions of a form.

When `single` is clearly better, the catalog offers that form. The Python models stay as they are.
