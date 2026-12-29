"""The cards and texts of the Local Services Agent, which the web page and the terminal both use."""

from typing import Any

from ag_ui_kit import (
    Card,
    ComponentRegistry,
    Fields,
    Header,
    Labels,
    Progress,
    Table,
    Task,
    Tasks,
    Text,
)

cards = ComponentRegistry()
# The names of the tools say little to a reader who does not know the server
labels = Labels(tools={"ps": "Look for containers", "up": "Start services"})


# --8<-- [start:containers]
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


# --8<-- [end:containers]


# --8<-- [start:approval]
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


# --8<-- [end:approval]


# --8<-- [start:progress]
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


# --8<-- [end:progress]
