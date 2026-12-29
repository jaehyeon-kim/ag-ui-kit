"""A question that the user answers before a tool runs."""

# --8<-- [start:example]
from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import ask_approval, finish_tool, say


def after_answer(run_input):
    """Run the tool or not, from the answer that the second run brings."""
    if run_input.resume[0].payload["approved"]:
        return [finish_tool("cancelled"), say("Order 1042 is cancelled.")]
    return say("I left order 1042 as it is.")


agent = ScriptedAgent(
    [ask_approval("cancel_order", {"order_id": 1042}), after_answer], repeat=True
)
options = {"title": "Shop Assistant", "suggestions": ["Cancel order 1042."]}
# --8<-- [end:example]


if __name__ == "__main__":
    from open_chat import open_chat

    open_chat(agent, options)
