"""The cards of Shop Operations, which the web page and the terminal both use."""

from typing import Any

from ag_ui_kit import Card, ComponentRegistry, Link, Links, Tab, Tabs, Text
from examples.local_services_agent.cards import containers_card, up
from examples.simulation_agent.cards import runs

cards = ComponentRegistry()
KAFKA_UI = "http://127.0.0.1:8086"

# The approval of odctl's `up` is asked by the coordinator's own tool here
cards.approval("start_services")(up)


# --8<-- [start:shop]
@cards.state()
def shop(found: dict[str, Any]) -> Card | None:
    """
    Show what the two agents found, each in its own tab.

    Args:
        found (dict[str, Any]): The state of the coordinator.

    Returns:
        Card | None: The two tabs, or nothing before the first look.
    """
    if found.get("containers") is None:
        return None
    services = containers_card(found["containers"])
    simulation = runs(found["runs"])
    if simulation is None:
        text = Text(text="No orders were sent.", style="muted")
        simulation = Card(widgets=[text])
    else:
        topic = Link(title="Orders in Kafka UI", url=KAFKA_UI, text="Topic sim-events")
        simulation.widgets.append(Links(items=[topic]))
    tabs = [
        Tab(label="Services", widgets=services.widgets),
        Tab(label="Simulation", widgets=simulation.widgets),
    ]
    return Card(widgets=[Tabs(tabs=tabs)])


# --8<-- [end:shop]
