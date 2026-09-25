# Research

Research behind this project, done on 25 Sep 2026 from official docs, source code, PyPI, npm and GitHub. Estimates are marked as estimates; nothing here was built or run.

## Why this project

AG-UI, CopilotKit and Next.js were first considered as the front end for evaluating and monitoring agents. They are not suited to that: evaluation and monitoring are covered by MLflow (see [Tracing and evaluation](#tracing-and-evaluation-stay-with-mlflow)). What AG-UI is good at is generative UI, where an agent drives what the user interface shows.

Learning React, Next.js, CopilotKit's components and TypeScript only for generative UI is a large cost for a Python data and ML engineer, and pays off only if front-end work is itself a goal. NiceGUI already covers dashboards, chat with streaming, and review pages in Python. The plan is to keep the agent side standard, speaking AG-UI, and write the client in Python with NiceGUI as the renderer. A React client can still be added later without changing the agent.

## AG-UI

AG-UI is an open, event-based protocol between an agent back end and a user-facing application ([repo](https://github.com/ag-ui-protocol/ag-ui), [docs](https://docs.ag-ui.com/)).

- **Transport:** the client sends a run request (`RunAgentInput`: thread, run, messages, tools, state) and the agent answers with Server-Sent Events. The Python encoder sets the content type `text/event-stream` and writes each event as `data: {json}` followed by a blank line ([encoder.py](https://github.com/ag-ui-protocol/ag-ui/blob/main/sdks/python/ag_ui/encoder/encoder.py)).
- **Events:** 31 types in the Python SDK's generated models ([models.py](https://github.com/ag-ui-protocol/ag-ui/blob/main/sdks/python/ag_ui/_generated/models.py)):
  - run lifecycle: `RUN_STARTED`, `RUN_FINISHED`, `RUN_ERROR`, `STEP_STARTED`, `STEP_FINISHED`;
  - text: `TEXT_MESSAGE_START`, `TEXT_MESSAGE_CONTENT`, `TEXT_MESSAGE_END`, `TEXT_MESSAGE_CHUNK`;
  - tools: `TOOL_CALL_START`, `TOOL_CALL_ARGS`, `TOOL_CALL_END`, `TOOL_CALL_CHUNK`, `TOOL_CALL_RESULT`;
  - state: `STATE_SNAPSHOT`, `STATE_DELTA`, `MESSAGES_SNAPSHOT`, `ACTIVITY_SNAPSHOT`, `ACTIVITY_DELTA`;
  - reasoning: `REASONING_START`, `REASONING_MESSAGE_START`, `REASONING_MESSAGE_CONTENT`, `REASONING_MESSAGE_END`, `REASONING_MESSAGE_CHUNK`, `REASONING_END`, `REASONING_ENCRYPTED_VALUE`;
  - sub-agents: `SUBAGENT_STARTED`, `SUBAGENT_FINISHED`, `SUBAGENT_ERROR`;
  - other: `RAW`, `CUSTOM`.
- **State updates:** `STATE_DELTA` carries JSON Patch operations, RFC 6902 (same file), which the `jsonpatch` library applies.

## Python SDK

`ag-ui-protocol` 1.0.0 on [PyPI](https://pypi.org/project/ag-ui-protocol/), source under [sdks/python](https://github.com/ag-ui-protocol/ag-ui/tree/main/sdks/python). It has two parts:
- `ag_ui.core`: the event and type models (Pydantic), including `RunAgentInput`;
- `ag_ui.encoder`: turns events into the stream an agent server sends.

It has no client. The event models can still parse events on the receiving side, so decoding each `data:` line is one model call. An open feature request, [#2799](https://github.com/ag-ui-protocol/ag-ui/issues/2799) "Python SDK: minimal client for text messages" (opened 18 Sep 2026, labelled `help wanted`, `Roadmap`, `proposal`, no pull request yet), says Python callers must hand-write the stream parsing, and proposes a client module that opens the stream and decodes it into the typed core events.

The same folder also holds an `a2ui_toolkit` package; only its name was seen, not what it does.

## Strands integration

`ag-ui-strands` 0.4.1 on [PyPI](https://pypi.org/project/ag-ui-strands/), "Implementation of the AG-UI protocol for AWS Strands Agents", maintained in the AG-UI repository under [integrations/aws-strands](https://github.com/ag-ui-protocol/ag-ui/tree/main/integrations/aws-strands) with Python and TypeScript versions. It covers the agent side: a Strands agent streams AG-UI events with no custom server code. The same folder lists integrations for LangGraph, CrewAI, LlamaIndex, Pydantic AI, Google ADK, Mastra, the Microsoft Agent Framework, the Claude Agent SDK and others.

## Prior art

Nothing like this project exists yet:
- GitHub has no repository or code combining AG-UI with NiceGUI, and no repositories matching "ag-ui python client", or AG-UI with Streamlit, Gradio or Textual.
- AG-UI's community SDKs are in C++, Dart, Go, Java, Kotlin, Ruby and Rust ([sdks/community](https://github.com/ag-ui-protocol/ag-ui/tree/main/sdks/community)); none is a Python client.
- [Discussion #538](https://github.com/ag-ui-protocol/ag-ui/discussions/538), "Streamlit or Gradio frontend support thoughts" (Sep 2025), asks for Python front ends. Its latest replies (Jan 2026) point only to a Pydantic AI Gradio example, which calls Pydantic AI directly rather than acting as a general AG-UI client.
- The closest pieces are Pydantic AI's `AGUIAdapter`, which is on the agent side ([docs](https://pydantic.dev/docs/ai/integrations/ui/ag-ui/)), the TypeScript [`@ag-ui/client`](https://www.npmjs.com/package/@ag-ui/client), and `httpx-sse`, which parses Server-Sent Events in Python.

So the stream client at the core of this project is the same thing issue #2799 proposes for the SDK. It can be built here first and offered upstream, keeping the NiceGUI rendering as this package.

## Generative UI in NiceGUI

Three kinds, by how much the agent decides:
- **Agent picks from components the app defines (easy):** the agent calls a tool such as "show forecast chart" with arguments, and NiceGUI code draws that chart. This covers most dashboard and assistant cases.
- **Agent sends a UI description (moderate):** the agent returns a structured description, such as a card with a table and a button, and the client maps each element type to a NiceGUI component, so the agent composes layouts from allowed parts. The `a2ui_toolkit` package may relate to this style; not checked.
- **Agent writes arbitrary HTML or code (possible, risky):** flexible, but it runs whatever the model produced in the page. Not planned.

The first two need no JavaScript. With AG-UI in the middle, the agent side stays standard (`ag-ui-strands`) and NiceGUI is only the renderer.

## Client scope and effort

The client posts a run request, reads the event stream (for example with `httpx`), parses each event with `ag_ui.core`, and updates NiceGUI components as events arrive; NiceGUI runs on asyncio, which fits. Effort grows with the events handled. These are estimates for part-time work:

| Level | Events | What it gives | Effort (estimate) |
|---|---|---|---|
| 1. Chat | run start, finish, error; text message start, content, end | streamed answers in a NiceGUI chat | 1 to 2 days |
| 2. Tools | tool call start, args, end, result | tool calls shown as they happen | about 1 more day |
| 3. Shared state | state snapshot and delta (JSON Patch) | the agent updates state and NiceGUI redraws charts or tables from it: generative UI | 1 to 2 more days |
| 4. Front-end tools and approval | tool calls run by the client, results sent back in a new run | human-in-the-loop confirmations | 2 to 3 more days |
| 5. The rest | reasoning, sub-agents, activity, custom, raw | full coverage | about a week more |

The fiddly parts are assembling a message from its start, content and end events, applying state patches in order, and the round trip in level 4. Levels 1 to 3 give a working generative UI in Python.

## Name

`ag-ui-nicegui` follows AG-UI's integration naming (`ag-ui-<name>`, as in `ag-ui-strands`), so it is found alongside other AG-UI packages, and states what it is. The module would be `ag_ui_nicegui`. On 25 Sep 2026 the name was free on PyPI and matched no GitHub repository; `nicegui-ag-ui`, `nicegui-agui` and `agui-nicegui` were also free.

## Tracing and evaluation stay with MLflow

Agents built with this client are traced and evaluated with MLflow, not in the UI. Three setups were compared for Strands:
- **Strands, Strands Evals and Tempo:** Strands sends OpenTelemetry traces to Grafana Tempo, which only stores and shows them. [Strands Evals](https://github.com/strands-agents/evals) (`strands-agents-evals` 1.4.0) has the richest agent evaluators (trajectory, tool use, simulated users, failure detectors) but cannot read traces from Tempo, and saves results as JSON files.
- **Strands, Strands Evals and Langfuse:** Langfuse's open-source edition has tracing, prompts, datasets, LLM judges and human annotation queues ([pricing](https://langfuse.com/pricing-self-host)), but self-hosting needs PostgreSQL, ClickHouse, Valkey and S3 storage plus about 8 GiB for its two containers, and Strands Evals' Langfuse provider pins `langfuse<4` and would fail against a new v4 server (inferred from [source](https://github.com/strands-agents/evals/blob/v1.4.0/src/strands_evals/providers/langfuse_provider.py)).
- **Strands and MLflow:** [`mlflow.strands.autolog()`](https://mlflow.org/docs/latest/genai/tracing/integrations/listing/strands/) traces agent, model and tool calls with cost; [`mlflow.genai.evaluate`](https://mlflow.org/docs/latest/genai/eval-monitor/running-evaluation/agents/) scores stored traces; the prompt registry and feedback on traces are open source. Chosen, because MLflow already runs for the ML projects and keeps traces, evaluations and prompts in one store.

MLflow's open-source edition has no review queue, but one can be built from `MlflowClient.set_trace_tag`, `mlflow.search_traces` and `mlflow.log_feedback`, with a NiceGUI page as the reviewer's screen: a natural first use of this project.
