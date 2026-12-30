# Components

A chat consists of two kinds of components. The parts of the chat are there for every agent, such as the message box and the approvals. The widgets stand in a card, which shows the result of a tool.

| Page | What it shows |
|---|---|
| [Chat](chat.md) | the window, the message box and the entries of an answer, with the option that turns each of them on |
| [Widgets](widgets/index.md) | tables, charts, forms, media and the other parts of a card, each with its fields |

Both pages show every component in the browser and in the terminal, with the code of an example. [Cards and Widgets](../guides/results-and-interfaces/cards-and-widgets.md) explains how a result becomes a card, and [Theme and Icons](../configuration/theme-and-icons.md) changes the look.

=== "Web"

    ![A page with the title Shop Assistant, a question of the user, the answer and the message box](../assets/chat/page-light.png#only-light){ width="760" loading=lazy }
    ![A page with the title Shop Assistant, a question of the user, the answer and the message box](../assets/chat/page-dark.png#only-dark){ width="760" loading=lazy }

=== "Terminal"

    ![The same chat in a terminal, with the keys in the last line](../assets/chat/page-terminal.png){ width="760" loading=lazy }

A program can also draw a component of its own, in place of a card: [an element of NiceGUI](../guides/chat-features/web-channel.md#draw-a-component) or [a widget of Textual](../guides/chat-features/terminal-channel.md#draw-a-textual-widget).
