# Agent Skill

The agent skill is a folder of rules and references for ag-ui-kit in the [Agent Skills](https://agentskills.io/) format, which Claude Code, Codex and other assistants read. An assistant loads it when a request is about a chat for a Python agent, such as:

> Put my Pydantic AI agent in the terminal, and show the result of its tool list_orders as a table.

______________________________________________________________________

## Steps

The skill sets the order of the work:

1. Give the agent an address that speaks AG-UI.
1. Open a chat with it, without cards.
1. Add a card for each result that is better seen as a table or a form.
1. Test the cards with a scripted agent, without a model.
1. Name the two commands that start the agent and the chat.

A card that follows the skill has this form:

```python
cards = ComponentRegistry()


@cards.tool("list_orders")
def orders(result):
    """Draw the orders that the tool returned."""
    columns = {"id": "Order", "customer": "Customer", "days_late": "Days late"}
    table = Table.from_records(result, columns=columns)
    chart = BarChart.from_records(
        result, labels="customer", series={"days_late": "Days late"}, unit="days"
    )
    return Card(
        widgets=[
            Header(text="Late orders"),
            Tabs(
                tabs=[
                    Tab(label="Table", widgets=[table]),
                    Tab(label="Chart", widgets=[chart]),
                ]
            ),
            Button(
                id="longest",
                label="Which has waited longest?",
                value="Which of these orders has waited longest?",
            ),
        ]
    )
```

______________________________________________________________________

## Files

The folder is [`skills/ag-ui-kit`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/v0.5.0/skills/ag-ui-kit) in the repository:

| File                        | What it holds                                                                                             |
| --------------------------- | --------------------------------------------------------------------------------------------------------- |
| `SKILL.md`                  | the order of work, the rules of cards and approvals, the options of a chat, and what to do for each error |
| `references/pydantic-ai.md` | an endpoint, shared state, approvals, MCP tools and several agents in Pydantic AI                         |
| `references/testing.md`     | tests with scripted agents and models, and the check of a stream                                          |
| `references/widgets.md`     | every widget with its fields and an example                                                               |
| `references/api.md`         | every public name with its arguments                                                                      |
| `references/cli.md`         | the help of every command                                                                                 |

The last three files are generated from the code, so they list what the release has.

______________________________________________________________________

## Install

The [plugin](https://jaehyeon.me/ag-ui-kit/latest/ai/plugin/index.md) installs the skill for Claude Code, Codex and Antigravity. For another tool, copy the folder into the place where the tool looks for skills. These lines copy it for Claude Code, for every project:

```bash
git clone --depth 1 --branch "v$(ag-ui-kit --version)" https://github.com/jaehyeon-kim/ag-ui-kit
mkdir -p ~/.claude/skills
cp -R ag-ui-kit/skills/ag-ui-kit ~/.claude/skills/
```

To install it for one project, copy it to `.claude/skills/` in that project. In Claude Code, `/skills` lists the loaded skills.

The skill does not install ag-ui-kit. The project needs the [package](https://jaehyeon.me/ag-ui-kit/latest/get-started/installation/#install).
