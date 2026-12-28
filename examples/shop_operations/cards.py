"""The cards of Shop Operations, which the web page and the terminal both use."""

from typing import Any

from ag_ui_kit import Card, ComponentRegistry, Header, Section
from examples.local_services_agent.cards import containers_card, up
from examples.simulation_agent.cards import runs_table

cards = ComponentRegistry()

# The approval of odctl's `up` is asked by the coordinator's own tool here
cards.approval("start_services")(up)


# --8<-- [start:reports]
@cards.tool("ask_services")
def services(report: dict[str, Any]) -> Card:
    """
    Show the containers that the services agent saw.

    Args:
        report (dict[str, Any]): The result of the coordinator's tool.

    Returns:
        Card: A table of the containers.
    """
    return containers_card(report["containers"])


@cards.tool("ask_simulation")
def simulation(report: dict[str, Any]) -> Card:
    """
    Show the runs of the simulation agent, and where their orders went.

    Args:
        report (dict[str, Any]): The result of the coordinator's tool.

    Returns:
        Card: A table of the runs and a section with the topic.
    """
    kafka_ui = (
        f"Read them in Kafka UI at http://127.0.0.1:8086, topic {report['topic']}."
    )
    return Card(
        widgets=[
            Header(text="An hour of the shop"),
            runs_table(report["runs"]),
            Section(title="Orders in Kafka", text=kafka_ui),
        ]
    )


# --8<-- [end:reports]
