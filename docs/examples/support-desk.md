# Support Desk

The Support Desk is an agent for the staff who answer the customers of a shop. It finds orders in PostgreSQL, and refunds or cancels them after an approval. desflow simulates the shop and writes the orders, odctl runs desflow and the database, and Ollama or a cloud provider runs the model. It shows:

- three [support cases](#support-cases), from the question to the refund
- [a database](#database) that a simulation fills
- [a language model](#language-model) that one setting changes
- [approvals](#changes-with-an-approval) that show what the database says
- [a form of the agent](#refund-form) that calls Python functions
- [photos](#photos), [ratings and tokens](#chat-options) kept in the database
- [a login](#login) on the web, and the same conversations in the terminal

=== "Web"

    ![The Support Desk in a web page: a card shows three late orders with a chart, the user asks for a refund of order 1020, sends the form with the price and the reason, and approves the refund](../assets/moving/support-desk-web.gif)

=== "Terminal"

    ![The Support Desk in a terminal: a card shows three late orders with a chart, the user asks for a refund of order 1020, sends the form with the price and the reason, and approves the refund](../assets/moving/support-desk-terminal.gif)

---

## Support Cases

The simulated shop has a customer for each of three common cases.

**A late order.** Order 1020 has waited for more than two days. The recording at the top starts with "Which orders are late?" and goes on with "Ana has waited too long. Refund order 1020." The form already holds the price and the reason.

**A damaged parcel.** Ana Souza sends a photo of a crushed box. The user attaches it with "The box arrived crushed. Keep this with order 1008." The card then shows the photo beside the order, and its button "Refund" opens the form:

![The Support Desk with a photo: the user drops the picture of a parcel, the card shows it beside order 1008, and a refund form writes the message to the customer](../assets/moving/support-desk-photo-web.gif)

**A change of mind.** Oskar Lind no longer wants a rain jacket that is not delivered yet. The user sends "Show the orders of Oskar Lind." and then "He no longer wants the jacket. Cancel order 1019." The agent cancels it after an approval:

![The Support Desk cancels an order: a table shows the orders of Oskar Lind, the user asks to cancel order 1019, reads the approval card and approves it](../assets/moving/support-desk-cancel-web.gif)

---

## Requirements

The example needs Docker, [odctl](https://jaehyeon.me/odctl/) and [Ollama](https://ollama.com/). `odctl up desflow-lite` starts the desflow server and PostgreSQL, and `ollama pull` downloads the two models:

```bash
uv tool install odctl
odctl init
odctl up desflow-lite
ollama pull qwen3.5:4b
ollama pull qwen3.5:9b
```

---

## Database

A [desflow](https://jaehyeon.me/desflow/) model simulates nine and a half days of the shop. One packer has more to do than there is time for, so orders wait:

```yaml title="examples/support_desk/shop.yaml:model"
resources:
  packers: {current_cap: 1, max_cap: 5}

services:
  # An order takes 9 hours to pack on average, and 30 hours to deliver
  packing: {dist: exponential, mean: 32400}
  delivery: {dist: normal, mean: 108000, std: 14400}

arrivals:
  # An order arrives every 9 hours on average
  orders:
    dist: exponential
    mean: 32400
    spawn: place
    key: {gen: sequence, start: 1001}
```

Two PostgreSQL sinks write the orders and their steps. Each run starts with empty tables:

```yaml title="examples/support_desk/shop.yaml:egress"
egress:
  - type: Postgres
    when: {expr: "record.task == 'place'"}
    config:
      # odctl sets POSTGRES_DSN for every simulation of its desflow server
      connection_dsn: ${POSTGRES_DSN}
      table_policy: drop_and_create
      tables:
        support_desk.orders:
          # event_id is the number of the order, and sim_ts the second it was placed
          columns:
            event_id: TEXT
            sim_ts: DOUBLE PRECISION
            timestamp: TEXT
            customer: TEXT
            email: TEXT
            item: TEXT
            cents: INTEGER
          primary_key: event_id
  - type: Postgres
    when: {expr: "record.task == 'pack' or record.task == 'deliver'"}
    config:
      connection_dsn: ${POSTGRES_DSN}
      table_policy: drop_and_create
      tables:
        support_desk.steps:
          columns:
            event_id: TEXT
            status: TEXT
            sim_ts: DOUBLE PRECISION
            timestamp: TEXT
          primary_key: [event_id, status]
```

The desk adds tables for what its users do:

```python title="examples/support_desk/database.py:tables"
_TABLES = """
CREATE TABLE IF NOT EXISTS support_desk.refunds (
    order_id TEXT NOT NULL, cents INTEGER NOT NULL CHECK (cents > 0),
    reason TEXT NOT NULL, paid_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS support_desk.photos (
    order_id TEXT PRIMARY KEY, type TEXT NOT NULL, data BYTEA NOT NULL
);
CREATE TABLE IF NOT EXISTS support_desk.ratings (
    message_id TEXT PRIMARY KEY, run_id TEXT, username TEXT, rating TEXT, comment TEXT
);
CREATE TABLE IF NOT EXISTS support_desk.usage (
    username TEXT PRIMARY KEY, tokens INTEGER NOT NULL
);
"""
```

An order is late when it has waited more than two days. No row says so: it follows from the time of the order and its last step.

```python title="examples/support_desk/database.py:late"
def late_orders() -> list[dict[str, Any]]:
    """
    Read the late orders.

    Returns:
        list[dict[str, Any]]: The orders, the one that waits longest first.
    """
    with _opened() as db:
        rows = db.execute(_ORDERS + " ORDER BY o.sim_ts").fetchall()
    return [order for order in map(_read, rows) if order["status"] == "late"]
```

---

## Language Model

The chat offers the choices Fast and Thorough. `model.py` turns each into a model, from a name with a provider:

```python title="examples/support_desk/model.py:models"
# The setting "Model" of the chat, and the model behind each choice
NAMES = {
    "fast": os.environ.get("SUPPORT_DESK_FAST", "ollama:qwen3.5:4b"),
    "thorough": os.environ.get("SUPPORT_DESK_THOROUGH", "ollama:qwen3.5:9b"),
}


def build(name: str) -> Model:
    """
    Build a model from its name. This is the only place that knows the providers.

    Args:
        name (str): A provider and a model, such as `ollama:qwen3.5:4b` or
            `anthropic:claude-sonnet-5-6`, or `scripted` for fixed answers.

    Returns:
        Model: Any model of Pydantic AI.
    """
    if name == "scripted":
        return scripted_model(answer)
    os.environ.setdefault("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1")
    return infer_model(name)
```

Two variables name other models. For a cloud provider, set its key too:

```bash
export SUPPORT_DESK_FAST=anthropic:claude-haiku-5-5
export SUPPORT_DESK_THOROUGH=anthropic:claude-opus-5-6
export ANTHROPIC_API_KEY=...
uv run --all-extras --with "pydantic-ai-slim[anthropic]" python -m examples.support_desk.agent
```

`openai:` and any server with the API of OpenAI work without `--with`. [Pydantic AI](https://pydantic.dev/docs/ai/models/overview/) lists the providers. For a gateway or a model of another kind, return it from `build`. The name `scripted` gives fixed answers without a model.

The model needs tool calls, and pictures for the photos.

The chat sends the choice with each run, and the endpoint reads it:

```python title="examples/support_desk/agent.py:endpoint"
# Keeps the messages of each thread on this side. An approval then continues from the
# call that the agent really made, and not from what a client sends back.
conversations = InMemoryConversationStore()


async def run(request: Request) -> Response:
    """Answer one AG-UI run, with the model that the user chose."""
    adapter = await AGUIAdapter.from_request(
        request, agent=agent, conversation_store=conversations, include_usage=True
    )
    chosen = adapter.run_input.forwarded_props or {}
    # Another client than the chat of this example sends no settings, or any text
    model = MODELS.get(chosen.get("model", ""), MODELS["fast"])
    return adapter.streaming_response(adapter.run_stream(model=model))


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    database.prepare()
    uvicorn.run(app, host="127.0.0.1", port=8000)
```

---

## Changes with an Approval

`requires_approval=True` lets a tool run only after an [approval](../guides/approvals.md). The rules stand in the database module and not in the instructions, because a model can be wrong:

```python title="examples/support_desk/agent.py:change"
@agent.tool_plain(requires_approval=True)
def cancel_order(order_id: int) -> dict[str, Any]:
    """Cancel one order that is not delivered. A person approves each call."""
    try:
        return database.cancel(order_id)
    except ValueError as error:
        raise ModelRetry(str(error)) from error


@agent.tool_plain(requires_approval=True)
def refund_order(order_id: int, amount: float, reason: str) -> dict[str, Any]:
    """Pay back an amount in euros. A person approves each call."""
    try:
        return database.refund(order_id, amount, reason)
    except ValueError as error:
        raise ModelRetry(str(error)) from error
```

A refund locks the order, checks what is left and writes the row in one transaction. Two refunds at the same moment cannot pay back more than the price:

```python title="examples/support_desk/database.py:refund"
def refund(order_id: int, amount: float, reason: str) -> dict[str, Any]:
    """
    Pay back a part of the price or all of it.

    Args:
        order_id (int): The number of the order.
        amount (float): The amount in euros.
        reason (str): Why the customer gets it.

    Returns:
        dict[str, Any]: The order as it is now.

    Raises:
        ValueError: There is no such order, or less than the amount is left.
    """
    with _opened() as db:
        order = _locked(db, order_id)
        if problem := refund_problem(order, amount):
            raise ValueError(problem)
        db.execute(
            "INSERT INTO support_desk.refunds (order_id, cents, reason) "
            "VALUES (%s, %s, %s)",
            [str(order_id), round(amount * 100), reason],
        )
        return order | {"refunded": round(order["refunded"] + amount, 2)}


def refund_problem(order: dict[str, Any] | None, amount: float) -> str:
    """
    Say why an amount cannot be paid back.

    Args:
        order (dict[str, Any] | None): The order, or None when there is none.
        amount (float): The amount in euros.

    Returns:
        str: The reason, or an empty text when it can.
    """
    if order is None:
        return "There is no such order."
    left = round((order["price"] - order["refunded"]) * 100)
    if left == 0:
        return "The whole price is paid back."
    if not 1 <= round(amount * 100) <= left:
        return f"The refund has to be from 0.01 to {left / 100:.2f} €."
    return ""
```

The card of the approval reads the order from the database, so the user sees the customer and the item, and not only the number that the model chose:

```python title="examples/support_desk/cards.py:approval"
@cards.approval("refund_order")
@cards.approval("cancel_order")
def approve(arguments: dict[str, Any]) -> Card:
    """
    Show what the database says of the order that a call would change.

    Args:
        arguments (dict[str, Any]): The arguments of the call that waits.

    Returns:
        Card: The order, and the amount of a refund.
    """
    number = arguments["order_id"]
    details = database.read_order(number)
    shown = {"Order": number}
    if details is not None:
        shown |= {"Customer": details["customer"], "Item": details["item"]}
    if "amount" not in arguments:
        return Card(
            widgets=[Header(text="Cancel this order?"), Fields.from_mapping(shown)]
        )
    shown |= {"Amount": f"{arguments['amount']:.2f} €", "Reason": arguments["reason"]}
    return Card(widgets=[Header(text="Pay this back?"), Fields.from_mapping(shown)])
```

---

## Refund Form

The agent sends the form as an [A2UI card](../guides/agent-interfaces.md). Its tool returns the messages that draw it:

```python title="examples/support_desk/agent.py:form"
@agent.tool_plain
def refund_form(order_id: int) -> dict[str, Any]:
    """Show the user a form for the refund of an order. The next message has the answers."""
    order = get_order(order_id)
    return {"a2ui_operations": refund_card(order)}
```

```python title="examples/support_desk/refund_form.py:card"
def refund_card(order: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Describe the refund form of an order as A2UI.

    Args:
        order (dict[str, Any]): The order.

    Returns:
        list[dict[str, Any]]: The messages that draw the form.
    """
    number = order["id"]
    amount, reason = {"@path": "/amount"}, {"@path": "/reason"}
    answers = {"order_id": number, "amount": amount, "reason": reason}
    components = [
        {
            "id": "root",
            "component": "Card",
            "widgets": ["title", "left", "amount", "reason", "preview", "send"],
        },
        {
            "id": "title",
            "component": "Header",
            "text": f"Refund order {number}",
            "subtitle": f"{order['item']} for {order['customer']}",
        },
        {
            "id": "left",
            "component": "Metrics",
            "items": [
                {
                    "label": "Can be paid back",
                    "value": {"@call": "left_to_refund", "args": {"order_id": number}},
                }
            ],
        },
        {
            "id": "amount",
            "component": "NumberInput",
            "label": "Amount in €",
            "value": amount,
            "@checks": [
                {
                    "condition": {
                        "@call": "may_refund",
                        "args": {"order_id": number, "amount": amount},
                    }
                }
            ],
        },
        {
            "id": "reason",
            "component": "Select",
            "label": "Reason",
            "options": [{"label": reason, "value": reason} for reason in _REASONS],
            "look": "list",
            "value": reason,
        },
        {
            "id": "preview",
            "component": "Button",
            "label": "Preview the message",
            "action": {"functionCall": {"@call": "preview_message", "args": answers}},
        },
        {
            "id": "send",
            "component": "Button",
            "label": "Pay back",
            "style": "primary",
            "action": {"event": {"name": "refund", "context": answers}},
        },
    ]
    surface = {"surfaceId": f"refund-{number}"}
    first = "Late" if order["status"] == "late" else "Damaged"
    data = {"amount": order["price"] - order["refunded"], "reason": first}
    return [
        {"version": "1.0", "createSurface": {**surface, "catalogId": DESK}},
        {"version": "1.0", "updateComponents": {**surface, "components": components}},
        {"version": "1.0", "updateDataModel": {**surface, "value": data}},
    ]
```

The chat runs the three [catalog functions](../guides/catalog-functions.md) of the form, and the agent takes no part. One gives a value, one checks the amount, and one writes the message to the customer when the user presses a button:

```python title="examples/support_desk/refund_form.py:functions"
@catalog_function
def left_to_refund(order_id: int) -> str:
    """Return what can still be paid back for an order."""
    order = database.read_order(order_id)
    return "" if order is None else f"{order['price'] - order['refunded']:.2f} €"


@catalog_function
def may_refund(order_id: int, amount: float | None) -> dict[str, Any]:
    """Tell whether an amount can be paid back, and why not."""
    problem = database.refund_problem(database.read_order(order_id), amount or 0)
    return {"valid": not problem, "message": problem}


@catalog_function(needs_click=True)
def preview_message(order_id: int, amount: float | None, reason: str) -> str:
    """Write the message that the customer gets."""
    order = database.read_order(order_id)
    if order is None or database.refund_problem(order, amount or 0):
        return "Enter an amount that can be paid back."
    return (
        f"Dear {order['customer']}, we pay back {amount:.2f} € for your "
        f"{order['item'].lower()}. Reason: {reason.lower()}."
    )


a2ui = A2UI(
    catalog=Catalog(
        widgets=[Header, Metrics, NumberInput, Select, Actions, Button],
        functions=[left_to_refund, may_refund, preview_message],
        id=DESK,
    )
)
```

"Pay back" sends an event to the agent, which then calls `refund_order`. The database checks the amount again.

---

## Photos

A message can bring a photo, and `add_photo` keeps it with an order:

```python title="examples/support_desk/agent.py:photo"
@agent.tool
def add_photo(ctx: RunContext, order_id: int) -> dict[str, Any]:
    """Keep the photo of the user's last message with an order."""
    prompts = [
        part.content
        for message in ctx.messages
        if isinstance(message, ModelRequest)
        for part in message.parts
        if isinstance(part, UserPromptPart)
    ]
    parts = [] if not prompts or isinstance(prompts[-1], str) else prompts[-1]
    for part in parts:
        if isinstance(part, BinaryContent) and part.is_image:
            try:
                return database.keep_photo(order_id, part.media_type, part.data)
            except ValueError as error:
                raise ModelRetry(str(error)) from error
    raise ModelRetry("The last message of the user has no photo.")
```

One card function shows an order after four tools. It reads the photo from the database:

```python title="examples/support_desk/cards.py:order"
@cards.tool("get_order")
@cards.tool("add_photo")
@cards.tool("cancel_order")
@cards.tool("refund_order")
def order(details: dict[str, Any] | str) -> Card | None:
    """
    Show an order with its photo, and buttons for what can be done with it.

    Args:
        details (dict[str, Any] | str): The order, or why there is none.

    Returns:
        Card | None: The order.
    """
    if isinstance(details, str):
        return None
    number, status = details["id"], details["status"]
    fields = Fields.from_mapping(
        {
            "Customer": details["customer"],
            "Email": details["email"],
            "Price": f"{details['price']:.2f} €",
            "Refunded": f"{details['refunded']:.2f} €",
            "Status": status,
        }
    )
    photo = _photo(number)
    parts: list[Any] = (
        [fields] if photo is None else [Columns(columns=[[fields], [photo]])]
    )
    buttons: list[Any] = []
    if details["refunded"] < details["price"]:
        value = f"Refund order {number}."
        buttons.append(Button(id="refund", label="Refund", value=value))
    if status not in ("delivered", "cancelled"):
        value = f"Cancel order {number}."
        buttons.append(Button(id="cancel", label="Cancel the order", value=value))
    if buttons:
        parts.append(Actions(items=buttons))
    title = Header(text=f"Order {number}", subtitle=details["item"])
    return Card(widgets=[title, *parts])


def _photo(number: int) -> Image | None:
    """Put the photo of the database into the card itself."""
    if (found := database.read_photo(number)) is None:
        return None
    type_, data = found
    return Image(
        url=f"data:{type_};base64,{base64.b64encode(data).decode()}",
        alt=f"What the customer of order {number} sent",
        caption="Photo of the customer",
    )
```

---

## Chat Options

Both channels take the same options, from the [settings](../guides/web-channel.md#agent-settings) to the [conversations](../guides/conversations.md):

```python title="examples/support_desk/chat.py:options"
options: dict[str, Any] = {
    "title": "Support Desk",
    "cards": cards,
    "a2ui": a2ui,
    "settings": settings,
    "attachments": Attachments(types=["image/*"], max_size=1_000_000, max_count=1),
    "conversations": ConversationStore("support_desk.db", keep_days=90),
    "on_rating": rated,
    "on_usage": used,
    "show_usage": True,
    "suggestions": ["Which orders are late?", "Show the orders of Ana Souza."],
}
```

The two handlers write [ratings](../guides/web-channel.md#ratings) and [tokens](../guides/web-channel.md#token-usage) to the database:

```python title="examples/support_desk/chat.py:handlers"
def rated(message: MessageItem, session: ChatSession) -> None:
    """
    Keep a rating and its comment, with the run that wrote the answer.

    Args:
        message (MessageItem): The answer.
        session (ChatSession): The chat.
    """
    database.rate(
        message.id, message.run_id, session.user, message.rating, message.comment
    )


def used(usage: Usage, session: ChatSession) -> None:
    """
    Add the tokens of a run to those of its user.

    Args:
        usage (Usage): The tokens of the run.
        session (ChatSession): The chat.
    """
    database.count_tokens(session.user, usage.total_tokens or 0)
```

### Login

The web page asks for a name and a password. Each user has their own conversations, and the terminal opens those of the same name:

```python title="examples/support_desk/web.py:login"
@ui.page("/login")
def login() -> None:
    """Ask for the name and the password. A company asks its login service here."""

    async def enter() -> None:
        given = f"{name.value}\n{password.value}".encode()
        if hmac.compare_digest(given, f"{USER}\n{PASSWORD}".encode()):
            app.storage.user["name"] = name.value
            ui.navigate.to("/")
            return
        await asyncio.sleep(1)  # slows down a program that guesses
        ui.notify("The name or the password is wrong.")

    with ui.card().classes("absolute-center"):
        ui.label("Support Desk").classes("text-xl")
        name = ui.input("Name")
        password = ui.input("Password", password=True).on("keydown.enter", enter)
        ui.button("Log in", on_click=enter)
```

```python title="examples/support_desk/web.py:page"
@ui.page("/")
def page() -> RedirectResponse | None:
    """Open the chat of the user who has logged in."""
    name = app.storage.user.get("name")
    if name is None:
        return RedirectResponse("/login")

    def leave() -> None:
        app.storage.user.clear()
        ui.navigate.to("/login")

    ui.query(".nicegui-content").classes("p-0 gap-0")
    with ui.column().classes("w-full h-screen gap-0 no-wrap"):
        with ui.row().classes("w-full items-center justify-end px-4 py-1"):
            ui.label(name)
            ui.button("Log out", on_click=leave).props("flat dense no-caps")
        with ui.column().classes("w-full grow min-h-0"):
            web.chat(AGENT, user=name, **options)
    return None
```

The defaults are `user` and `password`. `SUPPORT_DESK_USER` and `SUPPORT_DESK_PASSWORD` change them. See [Serve Several Users](../guides/web-channel.md#serve-several-users).

---

## Runnable Example

The folder [`examples/support_desk`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples/support_desk) holds the example. [Run an Example](index.md#run-an-example) installs its environment. Upload `shop.yaml` to the desflow server, and run it:

```bash
API=http://127.0.0.1:8090/api/v1
curl -u user:password -X PUT -F "files=@examples/support_desk/shop.yaml;filename=main.yaml" "$API/sims/support-desk"
sleep 5  # the server reads the file
curl -u user:password -X POST "$API/runs" -H "Content-Type: application/json" \
  -d '{"simulation": "support-desk"}'
```

The page of the server at `http://127.0.0.1:8090` does the same without curl, and shows the run. A second run restores the orders, and the refunds and photos stay.

Start the agent:

```bash
uv run --all-extras python -m examples.support_desk.agent
```

Then open one of the chats in a second terminal. The web page is at `http://127.0.0.1:8080`:

```bash
uv run --all-extras python -m examples.support_desk.web
uv run --all-extras python -m examples.support_desk.terminal
```

Send "Which orders are late?". A model chooses its own words for the last line:

```text
┃ Which orders are late?

✓ Late orders

    Late orders

    Orders                            Worth
    3                                 189.00 €

    Days since the order
    1017 █████████████████████████████████████████████████████████ 3
    1019 █████████████████████████████████████████████████████     2.8
    1020 ██████████████████████████████████████████████            2.4

    Order   Customer     Item          Price     Status
    ───────────────────────────────────────────────────
    1017    Noah Berg    Wool scarf    48.00 €   late
    1019    Oskar Lind   Rain jacket   89.00 €   late
    1020    Ana Souza    Linen shirt   52.00 €   late

  3 orders are late.
  Tokens: 106 (100 in, 6 out)
```

Then try the messages of the [support cases](#support-cases).
