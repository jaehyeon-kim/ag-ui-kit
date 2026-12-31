# Why ag-ui-kit

AG-UI defines how an agent and an interface talk to each other, and leaves the interface to a client. ag-ui-kit is such a client in Python, for the web and the terminal. This page compares it with the other ways to build the interface, and lists its limits.

______________________________________________________________________

## Comparison

| Client                                                        | Language               | Where the chat runs          | Suits                                               |
| ------------------------------------------------------------- | ---------------------- | ---------------------------- | --------------------------------------------------- |
| ag-ui-kit                                                     | Python                 | a NiceGUI page or a terminal | an agent in Python whose interface is in Python too |
| [CopilotKit](https://docs.copilotkit.ai/)                     | TypeScript, with React | a React application          | a product that is a React application               |
| [reflex-agentkit](https://github.com/ecrespo/reflex-agentkit) | Python                 | a Reflex page                | an application that uses Reflex                     |
| written by hand                                               | any                    | any                          | a chat that only shows streamed text                |

______________________________________________________________________

## React Client

CopilotKit is a set of React components for AG-UI. An agent in Python then has a second project in TypeScript, with a build of its own. With ag-ui-kit, the functions that draw the results of the agent are Python functions in the same project.

The components of a React client are part of the React page. ag-ui-kit cannot do that: it draws in a NiceGUI page.

______________________________________________________________________

## Client for One Framework

reflex-agentkit draws in the Reflex web framework. ag-ui-kit draws the same cards in a web page and in a terminal, and a new channel implements [one interface](https://jaehyeon.me/ag-ui-kit/latest/how-it-works/#channels).

______________________________________________________________________

## Chat Written by Hand

A window that shows streamed text takes little code. The rest of AG-UI takes more:

- A run can stop with several questions, and the next run must bring an answer to every one.
- State arrives as a whole, and then as patches that must be applied in order.
- The result of a front-end tool has to be sent back in a new run.
- A stream can break these rules, and the chat has to say so and go on.

The module `ag_ui_kit.client` does these without a user interface, and any Python program can use its [`ChatSession`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.ChatSession).

______________________________________________________________________

## Limits

- **Channels:** there are two, web and terminal. There is none for a chat platform such as Microsoft Teams.
- **Agent:** ag-ui-kit is a client only. The agent needs a framework that serves AG-UI, such as Pydantic AI.
- **Conversations:** a chat keeps them in memory, and they are gone when its program ends, unless it has [a store](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/index.md).
- **One server:** a web chat runs in one Python process, and `ConversationStore` is a file on that computer. A [custom store](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/#custom-store) can use a database.
