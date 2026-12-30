# Local Services Agent

The Local Services Agent is a Pydantic AI agent that looks up the data services on a computer, and starts one after an approval. Its tools come from the MCP server of [odctl](https://jaehyeon.me/odctl/), which runs the services in Docker. It shows:

- [an approval](#tools-and-the-approval) for one tool of an MCP server
- [progress](#progress-of-a-start) of a tool that takes minutes, as an activity
- [cards](#other-cards) for the result of a tool and for the approval

=== "Web"

    ![The agent finds no container and asks before it starts Kafka. A bar and a list show each service as it starts, and then a table shows the running containers](../assets/moving/local-services-agent-web.gif)

=== "Terminal"

    ![In a terminal, the agent finds no container and asks before it starts Kafka. A bar and a list show each service as it starts, and then a table shows the running containers](../assets/moving/local-services-agent-terminal.gif)

---

<a id="before-the-first-run"></a>

## Requirements

The agent needs Docker and odctl. `odctl init` creates the folder with the settings of the services:

```bash
uv tool install "odctl[mcp]>=1.15.0"
(cd examples/local_services_agent && odctl init)
```

---

## Tools and the Approval

`MCPToolset` of Pydantic AI starts the server and offers its tools to the model. `filtered` keeps the tools that read, and `up`, which starts services. `approval_required` ends the run with a question before `up`:

```python title="examples/local_services_agent/agent.py:toolset"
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
    process_tool_call=report_start,
    init_timeout=30,
    # The first start of a service downloads its images
    read_timeout=1800,
)
```

The agent lists `DeferredToolRequests` as an output, because a run can end with a question:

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

---

## Progress of a Start

`up` answers only when every service runs, which can take minutes. `process_tool_call` of the toolset takes a function that makes each call to the server. While `up` runs, `report_start` asks odctl every second how far each service has come, and sends the answer to the chat as an activity:

```python title="examples/local_services_agent/agent.py:progress"
# A server of odctl runs one tool at a time, so a second one looks while `up` runs.
# Without --allow-changes it can only read.
watcher = MCPToolset[Any](
    StdioTransport("odctl", ["mcp"], env=dict(os.environ), cwd=str(FOLDER)),
    init_timeout=30,
)
SECONDS_BETWEEN_LOOKS = 1.0


@dataclass(kw_only=True)
class StartProgress(CustomEvent):
    """How far the services have come, which the chat receives as an activity."""

    call_id: str
    services: list[dict[str, str]]

    def to_payload(self) -> ActivitySnapshotEvent:
        """
        Return what the chat receives.

        Returns:
            ActivitySnapshotEvent: The event. The same id changes the same card.
        """
        return ActivitySnapshotEvent(
            message_id=f"start-{self.call_id}",
            activity_type="start_services",
            content={"services": self.services},
        )


async def report_start(
    ctx: RunContext[Any], call_tool: CallToolFunc, name: str, args: dict[str, Any]
) -> Any:
    """
    Call a tool of odctl. While `up` runs, tell the chat how far each service has come.

    Args:
        ctx (RunContext[Any]): The run of the agent.
        call_tool (CallToolFunc): Calls the tool on the MCP server.
        name (str): The name of the tool.
        args (dict[str, Any]): The arguments that the model chose.

    Returns:
        Any: The result of the tool.
    """
    if name != "up":
        return await call_tool(name, args)

    async def look(end: str | None = None) -> None:
        try:
            found = await watcher.direct_call_tool("ps", {"profiles": args["profiles"]})
        except ModelRetry:
            return  # a look that fails must not end the start
        containers = {c["service"]: c for c in found["containers"]}
        services = [
            {"name": service, "status": status_of(containers.get(service), end)}
            for service in names
        ]
        await ctx.emit(StartProgress(call_id=str(ctx.tool_call_id), services=services))

    async with watcher:
        names: list[str] = []
        for profile in args["profiles"]:
            found = await watcher.direct_call_tool("explain", {"profile": profile})
            names += [s["name"] for s in found["services"] if s["name"] not in names]
        starting = asyncio.ensure_future(call_tool(name, args))
        try:
            while not starting.done():
                await look()
                await asyncio.wait([starting], timeout=SECONDS_BETWEEN_LOOKS)
        finally:
            # The user can stop the run while the services start
            starting.cancel()
        await look("failed" if starting.exception() else "done")
        return starting.result()


def status_of(container: dict[str, Any] | None, end: str | None = None) -> str:
    """
    Turn the state of a container into the status of a step.

    Args:
        container (dict[str, Any] | None): The container, as odctl describes it.
        end (str | None): How `up` ended, "done" or "failed", or None while it runs.

    Returns:
        str: A status of `Task`.
    """
    if container is None:
        return "skipped" if end else "waiting"
    if container["state"] == "running" and container["health"] in (None, "healthy"):
        return "done"
    if end == "done" and container["state"] == "exited":
        # A service that only prepares another one ends by itself
        return "done"
    return "failed" if end else "running"
```

An activity with the same id changes its card in place. The card draws it as [`Progress`](../widgets/data/progress.md) and [`Tasks`](../widgets/data/tasks.md):

```python title="examples/local_services_agent/cards.py:progress"
@cards.activity("start_services")
def start(content: dict[str, Any]) -> Card:
    """
    Show how far the services have come. Each look of the agent changes this card.

    Args:
        content (dict[str, Any]): The content of the activity.

    Returns:
        Card: A bar for the whole start, and one line for each service.
    """
    services = content["services"]
    ready = sum(service["status"] == "done" for service in services)
    return Card(
        widgets=[
            Progress(label="Start of the services", value=ready, max=len(services)),
            Tasks(items=[Task(title=s["name"], status=s["status"]) for s in services]),
        ]
    )
```

---

## Other Cards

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

---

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

Send "Is Kafka running? Start it if not.". With Kafka stopped, the chat asks first. After Approve, the conversation in the terminal reads:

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

    Start of the services                                        100 %
    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    4 of 4 done
    ✓ connect
    ✓ kafka
    ✓ kafka-ui
    ✓ karapace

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

The first start downloads the images, which takes minutes. `odctl down kafka-lite`, in the folder of the example, stops Kafka again.
