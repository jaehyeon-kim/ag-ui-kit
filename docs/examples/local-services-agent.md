# Local Services Agent

An agent that answers "Is Kafka running? Start it if not." It uses the tools of [odctl](https://jaehyeon.me/odctl/), which runs data services in Docker, through its MCP server. It asks before it starts anything.

=== "Web"

    ![The agent finds no container, asks before it starts Kafka, and shows the running containers in a table](../assets/moving/local-services-agent-web.gif)

=== "Terminal"

    ![In a terminal, the agent finds no container, asks before it starts Kafka, and shows the running containers in a table](../assets/moving/local-services-agent-terminal.gif)

## Before the First Run

It needs Docker and odctl. `odctl init` creates the folder with the settings of the services:

```bash
uv tool install "odctl[mcp]>=1.15.0"
(cd examples/local_services_agent && odctl init)
```

## Tools and the Approval

The agent gets the tools that read, and `up`, which starts services. `down` is left out, because it can remove data. `.approval_required()` stops the run before `up`:

```python title="examples/local_services_agent/agent.py:toolset"
FOLDER = Path(__file__).parent
# `down` is left out, because it can remove data
TOOLS = {"list", "explain", "ps", "info", "logs", "up"}


def with_approval(odctl: MCPToolset[Any]) -> AbstractToolset[Any]:
    """
    Keep the tools the agent may use, and ask the user before `up`.

    Args:
        odctl (MCPToolset[Any]): The tools of `odctl mcp --allow-changes`.

    Returns:
        AbstractToolset[Any]: The tools for the agent.
    """
    allowed = odctl.filtered(lambda ctx, tool: tool.name in TOOLS)
    # `up` can replace a container, and with it the data inside
    return allowed.approval_required(lambda ctx, tool, args: tool.name == "up")


odctl = MCPToolset[Any](
    StdioTransport(
        "odctl",
        ["mcp", "--allow-changes"],
        # Docker reads variables such as DOCKER_HOST, so the process gets them all
        env=dict(os.environ),
        cwd=str(FOLDER),
    ),
    init_timeout=30,
    # The first start of a service downloads its images
    read_timeout=1800,
)
```

```python title="examples/local_services_agent/agent.py:agent"
agent = Agent(
    example_model(answer),
    name="local_services_agent",
    output_type=[str, DeferredToolRequests],
    toolsets=[with_approval(odctl)],
    instructions=(
        "You look after the local services of a developer with the tools of odctl. "
        "Kafka is the profile kafka-lite. Follow these steps for every message, "
        "because a service can stop at any time and an earlier answer is out of date. "
        "1. Call the tool ps with the profile. 2. If the service does not run and the "
        "user asked to start it, call the tool up with the profile, then the tool ps "
        "again. 3. Answer in one sentence, because the interface shows the containers "
        "as a table. If the user denied up, say so."
    ),
)
```

## Cards

`ps` returns the containers, and its card shows them as a table:

```python title="examples/local_services_agent/cards.py:containers"
@cards.tool("ps")
def ps(result: dict[str, Any]) -> Card:
    """
    Show the containers that odctl found.

    Args:
        result (dict[str, Any]): The result of the tool `ps`.

    Returns:
        Card: A table of the containers, or a line that says that there are none.
    """
    return containers_card(result["containers"])


def containers_card(containers: list[dict[str, Any]]) -> Card:
    """
    Show containers as a table.

    Args:
        containers (list[dict[str, Any]]): The containers, as odctl describes them.

    Returns:
        Card: A header and the table, or a line that says that there are none.
    """
    if not containers:
        return Card(widgets=[Text(text="No container is running.", style="muted")])
    rows = [
        [
            container["name"],
            container["state"],
            container["health"] or "",
            ", ".join(str(port["host"]) for port in container["ports"]),
        ]
        for container in containers
    ]
    table = Table(columns=["Name", "State", "Health", "Port"], rows=rows)
    return Card(widgets=[Header(text="Containers"), table])
```

The approval shows every argument of the call. A model can set more than the profiles, such as `pull`, which downloads the images again:

```python title="examples/local_services_agent/cards.py:approval"
@cards.approval("up")
def up(arguments: dict[str, Any]) -> Card:
    """
    Ask before services start. ag-ui-kit adds the buttons Approve and Deny.

    Args:
        arguments (dict[str, Any]): The arguments of the call that waits.

    Returns:
        Card: The profiles that would start, and every other argument.
    """
    labels = {name: name.capitalize() for name in arguments}
    fields = Fields.from_mapping(arguments, labels=labels)
    return Card(widgets=[Header(text="Start these services?"), fields])
```

## Runnable Example

The folder [`examples/local_services_agent`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples/local_services_agent) holds the complete example. Start the agent, then open the chat in a second terminal:

```bash
uv run --all-extras python -m examples.local_services_agent.agent
```

```bash
uv run --all-extras python -m examples.local_services_agent.web
# or
uv run --all-extras python -m examples.local_services_agent.terminal
```

With Kafka stopped, the chat asks first. After Approve it shows the containers. This output is from the test of the example, which replays the answers of odctl:

```text
┃ Is Kafka running? Start it if not.

✓ Look for containers

    No container is running.

✓ Start services ▸

  ┃
  ┃  Start these services?
  ┃
  ┃  Profiles   kafka-lite
  ┃
  ┃  Approved
  ┃

✓ Look for containers

    Containers

    Name       State     Health    Port
    ───────────────────────────────────
    connect    running             8083
    kafka      running             9092
    kafka-ui   running             8086
    karapace   running   healthy   8081

  Kafka is running at 127.0.0.1:9092.
```

The first start downloads the images, which takes minutes. `odctl down kafka-lite`, in the example's folder, stops Kafka again.
