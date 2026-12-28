"""The scripts of the three agents of Shop Operations, for a run without a language model."""

from examples.local_services_agent.scripted import answer as services_answer
from examples.local_services_agent.scripted import kafka_port
from examples.models import Call, Turn
from examples.simulation_agent.scripted import answer as simulation_answer
from examples.simulation_agent.scripted import packers_in

__all__ = ["coordinator", "services_answer", "simulation"]

_HELP = (
    "Ask me to send an hour of orders with 3 packers to Kafka, and to start Kafka "
    "if it is not running."
)


def simulation(turn: Turn) -> str | list[Call]:
    """
    Answer as the Simulation Agent does, on the shop that writes to Kafka.

    Args:
        turn (Turn): The coordinator's question and the results so far.

    Returns:
        str | list[Call]: The next tool to call, or the text that ends the turn.
    """
    return simulation_answer(turn, file="shop_kafka.yaml")


def coordinator(turn: Turn) -> str | list[Call]:
    """
    Make sure that Kafka runs, then ask for the simulation.

    Args:
        turn (Turn): The user's question and the results so far.

    Returns:
        str | list[Call]: The next tool to call, or the text that ends the turn.
    """
    packers = packers_in(turn.question)
    if not packers:
        return _HELP

    called = [part.tool_name for part in turn.results]
    if turn.denied("start_services"):
        return "Kafka is not running, so I did not send the orders."
    if not called or called[-1] == "start_services":
        return [Call("ask_services", {"question": "Is Kafka running?"})]
    port = kafka_port(turn.result("ask_services").containers)
    if port == 0:
        return "Kafka has no port on this computer, so I did not send the orders."
    if port is None:
        if "start_services" in called:
            return "Kafka did not start, so I did not send the orders."
        return [Call("start_services", {"profiles": ["kafka-lite"]})]
    if "ask_simulation" not in called:
        question = f"Run an hour of the shop with {packers[0]} packers."
        return [Call("ask_simulation", {"question": question})]
    run = turn.result("ask_simulation").runs[-1]
    return f"The events of {run.packed} orders are in the topic sim-events."
