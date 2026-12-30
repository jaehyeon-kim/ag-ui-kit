"""A model server on this machine that answers from a script, in the providers' formats.

The agents of the other frameworks use the model client their users have: OpenAI's chat
completions (CrewAI and Strands), OpenAI's responses (LangGraph and the OpenAI Agents SDK)
and Gemini (Google ADK). Each reads the address of its provider from the environment, so
the same agent runs here without a key and without a call that leaves the machine.
"""

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import StreamingResponse
from starlette.routing import Route

THOUGHT = "The user wants to know something about the orders."


@dataclass
class Answer:
    """What the model says next: a text, or the call of one tool."""

    text: str = ""
    tool: str = ""
    arguments: dict[str, Any] | None = None
    thought: str = ""


# The word in a message that makes the model call a tool, with the tool's arguments
CALLS: dict[str, tuple[str, dict[str, Any]]] = {
    "late": ("list_orders", {"status": "late"}),
    "cancel": ("cancel_order", {"order_id": 1041}),
    "note": ("add_note", {"text": "Call Ana Souza"}),
    "open": ("open_page", {"page": "returns"}),
    # Each framework has its own form of the tool that starts a sub-agent
    "expert": ("ask_expert", {"input": "Which orders are late?"}),
    "specialist": (
        "task",
        {"description": "Which orders are late?", "subagent_type": "Expert"},
    ),
}


def answer(question: str, results: list[str], tools: list[str]) -> Answer:
    """Answer a question, once its tool has answered if it needs one."""
    for word, (tool, arguments) in CALLS.items():
        if word in question.lower():
            if results:
                return Answer(text=f"The tool answered: {results[-1]}")
            if tool not in tools:
                return Answer(text=f"I have no tool {tool}.")
            return Answer(tool=tool, arguments=arguments, thought=THOUGHT)
    return Answer(text="Hello, I look after the orders of the shop.")


def _text(content: Any) -> str:
    """The text of a message, which is a string or a list of parts."""
    if isinstance(content, str):
        return content
    return "".join(part.get("text", "") for part in content or [])


def _files(content: Any) -> list[str]:
    """The kinds of the parts of a message that are no text."""
    parts = content if isinstance(content, list) else []
    return [
        part.get("type") or next(iter(part))
        for part in parts
        if "text" not in part and "functionResponse" not in part
    ]


def _look(said: Answer, files: list[str]) -> Answer:
    """Name the files of the last message, when it has any."""
    return Answer(text=f"I got {', '.join(files)}.") if files else said


def _sse(data: dict[str, Any], event: str = "") -> str:
    """One event of the stream."""
    name = f"event: {event}\n" if event else ""
    return f"{name}data: {json.dumps(data)}\n\n"


def _pieces(text: str) -> list[str]:
    """The words of a text, so that it arrives in pieces."""
    return [word + " " for word in text.split(" ")[:-1]] + text.split(" ")[-1:]


async def chat_completions(request: Request) -> StreamingResponse:
    """OpenAI's chat completions, with the thoughts as `reasoning_content`."""
    body = await request.json()
    question = ""
    files: list[str] = []
    results: list[str] = []
    for message in body["messages"]:
        if message["role"] == "user":
            question, results = _text(message["content"]), []
            files = _files(message["content"])
        elif message["role"] == "tool":
            results.append(_text(message["content"]))
    tools = [tool["function"]["name"] for tool in body.get("tools") or []]
    said = _look(answer(question, results, tools), files)
    answer_id = uuid4().hex

    def chunk(delta: dict[str, Any], finish: str | None = None) -> str:
        choice = {"index": 0, "delta": delta, "finish_reason": finish}
        return _sse(
            {
                "id": f"chatcmpl-{answer_id}",
                "object": "chat.completion.chunk",
                "created": 0,
                "model": body["model"],
                "choices": [choice],
            }
        )

    async def stream() -> AsyncIterator[str]:
        yield chunk({"role": "assistant"})
        for piece in _pieces(said.thought) if said.thought else []:
            yield chunk({"reasoning_content": piece})
        if said.tool:
            call = {
                "index": 0,
                "id": f"call_{uuid4().hex[:12]}",
                "type": "function",
                "function": {
                    "name": said.tool,
                    "arguments": json.dumps(said.arguments),
                },
            }
            yield chunk({"tool_calls": [call]})
            yield chunk({}, "tool_calls")
        else:
            for piece in _pieces(said.text):
                yield chunk({"content": piece})
            yield chunk({}, "stop")
        if (body.get("stream_options") or {}).get("include_usage"):
            yield _sse(
                {
                    "id": f"chatcmpl-{answer_id}",
                    "object": "chat.completion.chunk",
                    "created": 0,
                    "model": body["model"],
                    "choices": [],
                    "usage": {
                        "prompt_tokens": 1,
                        "completion_tokens": 1,
                        "total_tokens": 2,
                    },
                }
            )
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")


async def responses(request: Request) -> StreamingResponse:
    """OpenAI's responses, with the thoughts as a summary of the reasoning."""
    body = await request.json()
    question = ""
    files: list[str] = []
    results: list[str] = []
    turns = body["input"]
    if isinstance(turns, str):
        turns = [{"role": "user", "content": turns}]
    for item in turns:
        if item.get("role") == "user":
            question, results = _text(item["content"]), []
            files = _files(item["content"])
        elif item.get("type") == "function_call_output":
            results.append(_text(item["output"]))
    tools = [tool.get("name", "") for tool in body.get("tools") or []]
    said = _look(answer(question, results, tools), files)
    # LangGraph keeps the message under this id
    answer_id = uuid4().hex
    output: list[dict[str, Any]] = []
    number = 0

    def event(kind: str, **fields: Any) -> str:
        nonlocal number
        number += 1
        return _sse({"type": kind, "sequence_number": number, **fields}, kind)

    def whole(status: str) -> dict[str, Any]:
        usage = {
            "input_tokens": 1,
            "input_tokens_details": {"cached_tokens": 0},
            "output_tokens": 1,
            "output_tokens_details": {"reasoning_tokens": 0},
            "total_tokens": 2,
        }
        return {
            "id": f"resp_{answer_id}",
            "object": "response",
            "created_at": 0,
            "status": status,
            "model": body["model"],
            "output": output,
            "parallel_tool_calls": True,
            "tool_choice": "auto",
            "tools": [],
            "usage": usage if status == "completed" else None,
        }

    async def stream() -> AsyncIterator[str]:
        yield event("response.created", response=whole("in_progress"))
        if said.thought:
            place: dict[str, Any] = {"item_id": f"rs_{uuid4().hex}", "output_index": 0}
            item: dict[str, Any] = {
                "id": place["item_id"],
                "type": "reasoning",
                "summary": [],
            }
            yield event("response.output_item.added", output_index=0, item=item)
            place["summary_index"] = 0
            part = {"type": "summary_text", "text": ""}
            yield event("response.reasoning_summary_part.added", part=part, **place)
            for piece in _pieces(said.thought):
                yield event(
                    "response.reasoning_summary_text.delta", delta=piece, **place
                )
            yield event(
                "response.reasoning_summary_text.done", text=said.thought, **place
            )
            part = {"type": "summary_text", "text": said.thought}
            yield event("response.reasoning_summary_part.done", part=part, **place)
            item = {**item, "summary": [part]}
            output.append(item)
            yield event("response.output_item.done", output_index=0, item=item)
        index = len(output)
        if said.tool:
            arguments = json.dumps(said.arguments)
            call = {
                "id": f"fc_{uuid4().hex}",
                "type": "function_call",
                "call_id": f"call_{uuid4().hex[:12]}",
                "name": said.tool,
                "arguments": "",
                "status": "in_progress",
            }
            place = {"item_id": call["id"], "output_index": index}
            yield event("response.output_item.added", output_index=index, item=call)
            yield event(
                "response.function_call_arguments.delta", delta=arguments, **place
            )
            yield event(
                "response.function_call_arguments.done",
                arguments=arguments,
                name=said.tool,
                **place,
            )
            item = {**call, "arguments": arguments, "status": "completed"}
        else:
            message = {
                "id": f"msg_{uuid4().hex}",
                "type": "message",
                "role": "assistant",
                "status": "in_progress",
                "content": [],
            }
            place = {
                "item_id": message["id"],
                "output_index": index,
                "content_index": 0,
            }
            yield event("response.output_item.added", output_index=index, item=message)
            text = {"type": "output_text", "text": "", "annotations": []}
            yield event("response.content_part.added", part=text, **place)
            for piece in _pieces(said.text):
                yield event(
                    "response.output_text.delta", delta=piece, logprobs=[], **place
                )
            yield event(
                "response.output_text.done", text=said.text, logprobs=[], **place
            )
            text = {**text, "text": said.text}
            yield event("response.content_part.done", part=text, **place)
            item = {**message, "status": "completed", "content": [text]}
        output.append(item)
        yield event("response.output_item.done", output_index=index, item=item)
        yield event("response.completed", response=whole("completed"))

    return StreamingResponse(stream(), media_type="text/event-stream")


async def gemini(request: Request) -> StreamingResponse:
    """Gemini's streamGenerateContent, with the thoughts as parts marked `thought`."""
    body = await request.json()
    question = ""
    files: list[str] = []
    results: list[str] = []
    for content in body["contents"]:
        if content.get("role") == "user":
            files = _files(content["parts"])
        for part in content["parts"]:
            if "functionResponse" in part:
                results.append(json.dumps(part["functionResponse"]["response"]))
            elif content.get("role") == "user" and "text" in part:
                question, results = part["text"], []
    declared = [
        function["name"]
        for tool in body.get("tools") or []
        for function in tool.get("functionDeclarations", [])
    ]
    said = _look(answer(question, results, declared), files)

    def chunk(part: dict[str, Any], finish: str | None = None) -> str:
        candidate: dict[str, Any] = {
            "index": 0,
            "content": {"role": "model", "parts": [part]},
        }
        if finish:
            candidate["finishReason"] = finish
        usage = {
            "promptTokenCount": 1,
            "candidatesTokenCount": 1,
            "totalTokenCount": 2,
        }
        return _sse({"candidates": [candidate], "usageMetadata": usage})

    async def stream() -> AsyncIterator[str]:
        for piece in _pieces(said.thought) if said.thought else []:
            yield chunk({"text": piece, "thought": True})
        if said.tool:
            call = {"name": said.tool, "args": said.arguments}
            yield chunk({"functionCall": call}, "STOP")
        else:
            for piece in _pieces(said.text):
                yield chunk({"text": piece})
            yield chunk({"text": ""}, "STOP")

    return StreamingResponse(stream(), media_type="text/event-stream")


app = Starlette(
    routes=[
        Route("/v1/chat/completions", chat_completions, methods=["POST"]),
        Route("/v1/responses", responses, methods=["POST"]),
        Route("/{version}/models/{call:path}", gemini, methods=["POST"]),
    ]
)
