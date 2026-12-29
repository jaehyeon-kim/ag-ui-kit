# Why ag-ui-kit

An agent that speaks AG-UI has no interface of its own. ag-ui-kit gives it one in Python. This page compares it with the other ways to build that interface.

## A React Client

[CopilotKit](https://docs.copilotkit.ai/) is the best-known client of AG-UI, and it is a set of React components. A team whose agent is in Python then writes and builds a second project in TypeScript. With ag-ui-kit, the functions that draw the agent's results are Python functions beside the agent's own code.

Use a React client when your product is a React application. Its components are part of the same page, which ag-ui-kit cannot give.

## A Client for One Framework

[reflex-agentkit](https://github.com/ecrespo/reflex-agentkit) is a Python client for the Reflex web framework. It fits an application that uses Reflex already. ag-ui-kit draws the same cards in a web page and in a terminal, and a new channel implements [one interface](https://jaehyeon.me/ag-ui-kit/latest/how-it-works/#channels).

## A Chat Written by Hand

A chat window that shows streamed text takes little code. The rest of AG-UI takes more:

- A run can stop with a question, and the next run must bring an answer to every one.
- State arrives as a whole, then as patches that must be applied in order.
- A tool of the interface needs its result sent back in a new run.
- A stream can break these rules, and the user should see a sentence and not a chat that stopped.

ag-ui-kit does these in one module without a user interface, `ag_ui_kit.client`, which any Python program can use.

## Limits

- It has two channels: web and terminal. There is none for `Slack` or another chat platform.
- A chat keeps its conversations in memory, and they are gone when its program ends. To keep them, give it [a file](https://jaehyeon.me/ag-ui-kit/latest/guides/conversations/index.md).
- It is a client. The agent needs a framework that serves AG-UI, such as Pydantic AI.
