"""The shop of the tests as a LangGraph graph."""

import json
from typing import Annotated, Any

from ag_ui_langgraph import LangGraphAgent, add_langgraph_fastapi_endpoint
from fastapi import FastAPI
from langchain.agents import create_agent
from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId, tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import InjectedState, ToolNode
from langgraph.types import Command, interrupt


class ShopState(MessagesState):
    """The messages, the front-end tools of the chat and the notes."""

    tools: list[Any]
    notes: list[str]


@tool
def list_orders(status: str) -> str:
    """List the orders with one status."""
    return json.dumps({"orders": [{"id": 1041, "status": status}]})


@tool
def cancel_order(order_id: int, call_id: Annotated[str, InjectedToolCallId]) -> str:
    """Cancel one order."""
    question = {
        "message": f"Cancel order {order_id}?",
        "tool_call_id": call_id,
        "response_schema": {
            "type": "object",
            "properties": {"approved": {"type": "boolean"}},
        },
    }
    if interrupt(question).get("approved") is not True:
        return "The user denied this call."
    return f"Order {order_id} is cancelled."


@tool
def add_note(
    text: str,
    state: Annotated[dict, InjectedState],
    call_id: Annotated[str, InjectedToolCallId],
) -> Command:
    """Add a note to the state."""
    done = ToolMessage("The note is added.", tool_call_id=call_id)
    notes = [*(state.get("notes") or []), text]
    return Command(update={"notes": notes, "messages": [done]})


model = ChatOpenAI(model="gpt-5", reasoning={"effort": "low", "summary": "auto"})
expert = create_agent(model, tools=[list_orders], name="Expert")


@tool
async def task(description: str, subagent_type: str) -> str:
    """Give a task to a sub-agent."""
    done = await expert.ainvoke(
        {"messages": [{"role": "user", "content": description}]}
    )
    return done["messages"][-1].text


BACK_END = [list_orders, cancel_order, add_note, task]


async def chat(state: ShopState) -> Command:
    """Ask the model, and run a tool of this side if it calls one."""
    tools = [*BACK_END, *(state.get("tools") or [])]
    reply = await model.bind_tools(tools).ainvoke(state["messages"])
    names = {t.name for t in BACK_END}
    # The chat runs its own tools, so the run ends when the model calls one of them
    here = any(call["name"] in names for call in reply.tool_calls)
    return Command(goto="tools" if here else "__end__", update={"messages": [reply]})


graph = StateGraph(ShopState)
graph.add_node(chat, destinations=("tools", "__end__"))
graph.add_node("tools", ToolNode(BACK_END))
graph.add_edge(START, "chat")
graph.add_edge("tools", "chat")

agent = LangGraphAgent(
    name="shop",
    graph=graph.compile(checkpointer=MemorySaver()),
    # Without it the graph pauses, but the chat gets no question to show
    emit_interrupt_outcome=True,
    # Without it the work of a sub-agent looks like that of the agent
    subagent_visibility="attributed",
)
app = FastAPI()
add_langgraph_fastapi_endpoint(app, agent, "/")
