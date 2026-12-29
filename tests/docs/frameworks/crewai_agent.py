"""The shop of the tests as a CrewAI flow."""

import json

from ag_ui_crewai import (
    CopilotKitState,
    add_crewai_flow_fastapi_endpoint,
    agui_feedback_provider,
    copilotkit_emit_state,
    copilotkit_emit_tool_result,
    copilotkit_stream,
)
from crewai.flow.flow import Flow, listen, or_, router, start
from crewai.flow.human_feedback import HumanFeedbackResult, human_feedback
from fastapi import FastAPI
from litellm import acompletion
from pydantic import Field


def _function(name: str, description: str, **arguments: str) -> dict:
    """Describe a tool to the model."""
    fields = {argument: {"type": kind} for argument, kind in arguments.items()}
    schema = {"type": "object", "properties": fields, "required": list(fields)}
    function = {"name": name, "description": description, "parameters": schema}
    return {"type": "function", "function": function}


TOOLS = [
    _function("list_orders", "List the orders with one status.", status="string"),
    _function("cancel_order", "Cancel one order.", order_id="integer"),
    _function("add_note", "Add a note to the state.", text="string"),
]


class ShopState(CopilotKitState):
    """The messages, the front-end tools of the chat and the notes."""

    notes: list[str] = Field(default_factory=list)


class ShopFlow(Flow[ShopState]):
    """Asks the model until it answers with a text or calls a tool of the chat."""

    async def _answer(self, call_id: str, result: str) -> None:
        """Give the result of a call to the chat and to the model."""
        await copilotkit_emit_tool_result(call_id, result)
        self.state.messages.append(
            {"role": "tool", "tool_call_id": call_id, "content": result}
        )

    @start()
    def begin(self) -> None:
        """Start with the last message."""

    @router(or_(begin, "tools ran", "cancel answered"))
    async def chat(self) -> str:
        """Ask the model for its next step."""
        response = await copilotkit_stream(
            await acompletion(
                model="openai/gpt-5",
                messages=self.state.messages,
                tools=[*TOOLS, *self.state.copilotkit.actions],
                stream=True,
            )
        )
        message = response.choices[0].message.model_dump(exclude_none=True)
        self.state.messages.append(message)
        names = {call["function"]["name"] for call in message.get("tool_calls") or []}
        if "cancel_order" in names:
            return "approval needed"
        # The chat runs its own tools, so the flow ends when the model calls one of them
        return "tools" if names & {"list_orders", "add_note"} else "done"

    @router("tools")
    async def run_tools(self) -> str:
        """Run the tools of this side."""
        for call in self.state.messages[-1]["tool_calls"]:
            arguments = json.loads(call["function"]["arguments"])
            if call["function"]["name"] == "list_orders":
                orders = [{"id": 1041, "status": arguments["status"]}]
                await self._answer(call["id"], json.dumps({"orders": orders}))
            else:
                self.state.notes.append(arguments["text"])
                await copilotkit_emit_state(self.state)
                await self._answer(call["id"], "The note is added.")
        return "tools ran"

    @listen("approval needed")
    @human_feedback(message="Cancel the order?", provider=agui_feedback_provider)
    def ask(self) -> str:
        """Pause until the user approves or denies."""
        return "cancel"

    @router(ask)
    async def cancel(self, answer: HumanFeedbackResult) -> str:
        """Cancel the order if the user approved it."""
        call = self.state.messages[-1]["tool_calls"][0]
        order_id = json.loads(call["function"]["arguments"])["order_id"]
        approved = json.loads(answer.feedback or "{}").get("approved") is True
        done = f"Order {order_id} is cancelled."
        await self._answer(
            call["id"], done if approved else "The user denied this call."
        )
        return "cancel answered"


app = FastAPI()
# Without the outcome the flow pauses, but the chat gets no question to show
add_crewai_flow_fastapi_endpoint(app, ShopFlow(), "/", emit_interrupt_outcome=True)
