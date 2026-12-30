# Support Desk

The Support Desk is the support chat of an online shop. A customer logs in, sees their orders, and asks about them in the chat in the corner of the page. The agent reads the orders from PostgreSQL, and cancels, swaps or refunds one after the customer has confirmed it. The page shows:

- [a database](#database) that a simulation fills with orders
- [the identity of the customer](#customer), which no message can change
- [confirmations](#confirmations) for a change that the shop allows
- [a refund form](#refund-form) of the agent, with Python functions behind it
- [forms for the shop](#forms-for-the-shop), which run Python functions and not the agent
- [pictures](#pictures) in both directions
- [the page of the shop](#page-of-the-shop), with a login, and the same chat in the terminal

=== "Web"

    ![The page of the shop with the orders of a customer: in the support chat the customer asks where the order is, then cancels the second linen shirt and confirms it, and the page shows the order as cancelled](../assets/moving/support-desk-web.gif)

=== "Terminal"

    ![The same chat in a terminal: a table shows two linen shirts, and the customer confirms that the second one is cancelled](../assets/moving/support-desk-terminal.gif)

---

## Requirements

- **Docker** runs the desflow server and PostgreSQL.
- **A language model** that can call tools runs on this computer or in the cloud. `LLM_MODEL` names its provider and the model:

| Provider | `LLM_MODEL` | What it needs |
|---|---|---|
| [Ollama](https://ollama.com/), on this computer | `ollama:qwen3.5:4b`, the default | `ollama pull qwen3.5:4b`, and no key |
| Anthropic | `anthropic:claude-sonnet-5-6` | the key in `ANTHROPIC_API_KEY` |
| OpenAI | `openai:gpt-5.6-sol` | the key in `OPENAI_API_KEY` |
| Google | `google:gemini-3.8-flash` | the key in `GOOGLE_API_KEY` |

[Use a Language Model](index.md#use-a-language-model) shows how to set the key, and names more providers. The photos of this example need a model that also reads pictures, as the models of the table do.

---

## Runnable Example

The files are in [`examples/support_desk`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples/support_desk). [odctl](https://jaehyeon.me/odctl/) starts the desflow server and PostgreSQL. `load.py` uploads the model of the shop to that server, runs it there, and waits until the orders are in PostgreSQL:

=== "uv"

    ```bash
    # 1. Install ag-ui-kit in a virtual environment
    uv venv
    source .venv/bin/activate
    uv pip install ag-ui-kit

    # 2. Download the example, and install what it needs
    ag-ui-kit examples get support-desk
    cd support-desk
    uv pip install -r requirements.txt

    # 3. Start the desflow server and PostgreSQL
    odctl up desflow-lite

    # 4. Load the orders
    python load.py

    # 5. Choose the language model, and start the agent
    export LLM_MODEL=ollama:qwen3.5:4b
    python agent.py
    ```

=== "pip"

    ```bash
    # 1. Install ag-ui-kit in a virtual environment
    python -m venv .venv
    source .venv/bin/activate
    pip install ag-ui-kit

    # 2. Download the example, and install what it needs
    ag-ui-kit examples get support-desk
    cd support-desk
    pip install -r requirements.txt

    # 3. Start the desflow server and PostgreSQL
    odctl up desflow-lite

    # 4. Load the orders
    python load.py

    # 5. Choose the language model, and start the agent
    export LLM_MODEL=ollama:qwen3.5:4b
    python agent.py
    ```

On Windows, `.venv\Scripts\activate` takes the place of `source .venv/bin/activate`. The page of the desflow server at `http://127.0.0.1:8090` shows the run, with the login `user` and `password`.

Then open one of the chats in a second terminal. The web page is at `http://127.0.0.1:8080`:

```bash
source .venv/bin/activate
cd support-desk
python web.py       # in the browser
python terminal.py  # in the terminal
```

Send "Where is my order?". The table comes from the database, and a model chooses its own words for the last lines:

```text
┃ Where is my order?

✓ Look up your orders

    On the way to you

    Item          Ordered     Status
    ──────────────────────────────────────
    Linen shirt   Wed 9 Dec   being packed
    Linen shirt   Tue 8 Dec   late

  Your linen shirt has left the shop, but it is late. I am sorry about
  the wait.
```

The dates depend on the day on which `load.py` has run. `odctl down --all` stops the services and removes their containers, with the data in them.

---

## Walkthrough

Open `http://127.0.0.1:8080` and log in with `user` and `password`. The customer is Ana Souza, who has two linen shirts on the way and two wool scarves that have arrived. The button in the corner of the page opens the chat. The same messages work in the terminal.

These steps repeat the first picture:

1. Send "Where is my order?". A table shows the two shirts, and one of them is late.
2. Send "I ordered the shirt twice by mistake. Can I still cancel the second one?". The chat asks before anything changes.
3. Click "Yes, please". The order is cancelled, and the page behind the chat shows it too.

**Returns and vouchers:** "How do returns work?" shows the rules, and a button for each order that can go back. "I have a voucher." opens a box for the code. `WELCOME10` is worth $10, and each customer can use it once:

![Two chats side by side: the rules for returns with two scarves that can go back, and the box for the code of a voucher](../assets/images/support-desk-returns.png)

**A damaged scarf:** the button "+" adds a photo to a message, and a file can also be dropped on the chat. `photos/wool-scarf.png` of the example will do. Send it with "My scarf arrived with a hole in it.". Choose in the form what is wrong and what should happen, agree, and click "Send":

![The customer drops a photo of a scarf into the chat, chooses in the form to keep it, and the order shows that half the price is paid back](../assets/moving/support-desk-refund-web.gif)

**Another item:** the second scarf can still go back. Send "Can I swap my scarf for something else?", choose an item in the carousel, and confirm the difference in price:

![The customer asks for another item in place of the scarf, chooses the canvas bag in the carousel and confirms the swap, which pays 17 dollars back](../assets/moving/support-desk-swap-web.gif)

**Reviews and spending:** "The scarves arrived, thank you!" asks for stars and a few words. "How much have I spent?" adds up the orders in a chart:

![Two chats side by side: five stars with a box for words about the delivery, and a bar chart of what the customer has spent on shirts and scarves](../assets/images/support-desk-review.png)

**Limits to try:** ask for the order of somebody else, such as "Where is order 1003?", or for a refund of $500. The agent finds only the customer's own orders, and no message changes an amount.

To try the steps again with the first orders, run `python load.py`. It takes back every change, and moves the orders to the days before today.

---

## Database

A [desflow](https://jaehyeon.me/desflow/) model simulates nine and a half days of the shop. One packer has more to do than there is time for, so some orders are late:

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

It writes the orders and their steps to PostgreSQL, in the tables `orders` and `steps` of the schema `support_desk`. The Support Desk adds tables for what a customer changes:

```python title="examples/support_desk/database.py:tables"
_TABLES = """
CREATE TABLE IF NOT EXISTS support_desk.refunds (
    order_id TEXT PRIMARY KEY, cents INTEGER NOT NULL CHECK (cents > 0),
    reason TEXT NOT NULL, paid_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS support_desk.cancellations (
    order_id TEXT PRIMARY KEY, cancelled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS support_desk.swaps (
    order_id TEXT PRIMARY KEY, item TEXT NOT NULL, cents INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS support_desk.photos (
    order_id TEXT, number INTEGER, type TEXT NOT NULL, data BYTEA NOT NULL,
    PRIMARY KEY (order_id, number)
);
CREATE TABLE IF NOT EXISTS support_desk.reviews (
    order_id TEXT PRIMARY KEY, stars INTEGER NOT NULL, words TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS support_desk.credits (
    email TEXT, code TEXT, cents INTEGER NOT NULL, PRIMARY KEY (email, code)
);
CREATE TABLE IF NOT EXISTS support_desk.ratings (
    message_id TEXT PRIMARY KEY, run_id TEXT, username TEXT, rating TEXT, comment TEXT
);
CREATE TABLE IF NOT EXISTS support_desk.usage (
    username TEXT PRIMARY KEY, tokens INTEGER NOT NULL
);
"""
```

The agent, the page and the terminal call `database.prepare()` when they start. It makes the missing tables, and says what to start when PostgreSQL does not answer or holds no orders.

The model names no date. `load.py` chooses the start, so the days of the simulation end today:

```python title="examples/support_desk/load.py:start_of"
def start_of(now: datetime) -> datetime:
    """
    Choose the start of the simulation, whose last orders come nine days later.

    Args:
        now (datetime): The present.

    Returns:
        datetime: 08:00 on the ninth day before today.
    """
    return now.replace(hour=8, minute=0, second=0, microsecond=0) - timedelta(days=9)
```

`load` empties the tables of the Support Desk, and runs the model with that start through the REST API of the desflow server. The run replaces the orders of an earlier one:

```python title="examples/support_desk/load.py:load"
def load(now: datetime) -> None:
    """
    Upload the model to the desflow server, run it, and wait until the orders are written.

    Args:
        now (datetime): The present.

    Raises:
        SystemExit: PostgreSQL or the server does not answer, or the run failed.
    """
    database.forget_changes()
    with httpx.Client(base_url=f"{URL}/api/v1", auth=LOGIN, timeout=30) as api:
        files = [("files", (MODEL.name, MODEL.read_bytes()))]
        _ask(api, "PUT", f"/sims/{NAME}", files=files)
        sim = _wait(api, f"/sims/{NAME}", "parse_status", {"pending"})
        if sim["parse_status"] != "ok":
            raise SystemExit(f"The server cannot read {MODEL.name}: {sim}")
        order = {"simulation": NAME, "logical_start_time": start_of(now).isoformat()}
        run = _ask(api, "POST", "/runs", json=order)
        path = f"/runs/{run['run_id']}"
        try:
            run = _wait(api, path, "status", _ACTIVE)
        except SystemExit:
            # It would write its rows between those of the next run
            api.post(f"{path}/stop")
            raise
        if run["status"] != "finished":
            raise SystemExit(f"The run {run['status']}: {run['error']}")
```

---

## Customer

The web page knows who has logged in, and sends the customer to the agent in a header with each run. The endpoint passes it to the tools as their dependency:

```python title="examples/support_desk/agent.py:endpoint"
# Keeps the messages of each thread on this side. An approval then continues from the
# call that the agent really made, and not from what a client sends back.
conversations = InMemoryConversationStore()


# A run is stopped after this many requests to the model, which could call tools forever
MOST_REQUESTS = 10


async def for_customers(events: AsyncIterator[BaseEvent]) -> AsyncIterator[BaseEvent]:
    """Leave out what the model thinks, and the text of an error."""
    async for event in events:
        if isinstance(event, RunErrorEvent):
            print(f"The run failed: {event.message}")
            text = "Something went wrong on our side. Please try again."
            yield event.model_copy(update={"message": text})
        elif not event.type.value.startswith("REASONING"):
            yield event


async def run(request: Request) -> Response:
    """Answer one AG-UI run for the customer that the web page has logged in."""
    # Only the shop's own server reaches this port. Elsewhere, take a signed token
    customer = request.headers.get("x-customer")
    if not customer:
        return PlainTextResponse("x-customer is missing", 401)
    adapter = await AGUIAdapter.from_request(
        request,
        agent=agent,
        conversation_store=conversations,
        conversation_scope=customer,
        include_usage=True,
    )
    # The store counts the requests of the whole conversation
    thread = await conversations.load(adapter.run_input.thread_id, scope=customer)
    before = thread.usage.requests if thread else 0
    limits = UsageLimits(request_limit=before + MOST_REQUESTS)
    events = adapter.run_stream(deps=customer, usage_limits=limits)
    return adapter.streaming_response(for_customers(events))


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    database.prepare()
    port = int(os.environ.get("AGENT_PORT", "8000"))
    uvicorn.run(app, host="127.0.0.1", port=port)
```

A run without the header gets the status 401. The agent listens on `127.0.0.1`, so only programs on the same computer reach it. An agent on a network needs a signed token in place of the plain address.

The tools read and change an order only together with its customer. The order of somebody else does not exist for the agent, whatever a message says:

```python title="examples/support_desk/agent.py:read"
@agent.tool
def my_orders(ctx: RunContext[str]) -> list[dict[str, Any]]:
    """Show the customer the orders that have not arrived yet."""
    arrived = ("delivered", "cancelled")
    return [o for o in database.orders_of(ctx.deps) if o["status"] not in arrived]


@agent.tool
def get_order(ctx: RunContext[str], order_id: int) -> dict[str, Any]:
    """Show the customer one of their orders, with its way so far."""
    return _own_order(ctx, order_id)


def _own_order(ctx: RunContext[str], order_id: int) -> dict[str, Any]:
    """Read an order of the customer. The order of somebody else does not exist here."""
    try:
        return database.read_order(ctx.deps, order_id)
    except ValueError as error:
        raise ModelRetry(str(error)) from error


def _refusal(problem: str | ValueError) -> str:
    """Say why the shop does not allow something. Another call would not change it."""
    return f"The shop does not allow it: {problem} Explain it to the customer."


def _another(ctx: RunContext[str], order: dict[str, Any]) -> str:
    """Name an order of the same item, when the customer can mean that one too."""
    for other in database.orders_of(ctx.deps):
        if other["item"] == order["item"] and not database.refund_problem(other):
            return f" Unless they mean order {other['id']}, the same item: call the tool with it."
    return ""
```

The instructions hold the customer's name and orders, so the customer gives neither a name nor a number:

```python title="examples/support_desk/agent.py:agent"
agent = Agent(
    language_model(),
    name="support_desk",
    # The email address of the customer, which every tool reads and no message can change
    deps_type=str,
    # DeferredToolRequests lets a run end with a question for the customer
    output_type=[str, DeferredToolRequests],
    capabilities=[PrepareTools(tools_for)],
    instructions=(
        "You are the support of an online shop and talk to a customer. Be friendly and "
        "brief: one or two sentences, without a list. The interface shows the result of "
        "each tool as a card, so never repeat its values. Call the tool at once, and "
        "never ask for a confirmation, because the interface does that. An order that is "
        "on its way has not arrived, also when it is late.\n"
        "Which tool:\n"
        "- Where is my order: my_orders\n"
        "- One order: get_order\n"
        "- Cancel an order: cancel_order\n"
        "- Damaged or wrong item: add_photos if the message has a photo, then "
        "refund_form at once\n"
        "- The event `refund`: refund_order\n"
        "- Another item in its place: show_products, and after the choice swap_order\n"
        "- What they have spent: my_spending\n"
        "- The rules for returns: return_rules\n"
        '- "I have a voucher": voucher_form at once. Never ask for the code\n'
        '- "I added a voucher" or "I gave the delivery stars": only thank them\n'
        '- "My order arrived, thank you": review_form at once, for an order that has '
        "arrived"
    ),
)


@agent.instructions
def who_is_here(ctx: RunContext[str]) -> str:
    """Tell the model about the customer, so that nobody has to give a name or a number."""
    orders = database.orders_of(ctx.deps)
    lines = [
        f"{o['id']}: {o['item']}, ordered {o['ordered']}, "
        f"{'late, ' * o['is_late']}{o['status']}"
        for o in reversed(orders)
    ]
    name = orders[0]["customer"] if orders else "a new customer"
    credit = database.credit(ctx.deps)
    rest = f", with ${credit:.2f} of credit for the next order" if credit else ""
    return (
        f"The customer is {name}{rest}. Their orders, from the first to the last: "
        f"{'; '.join(lines)}"
    )
```

`for_customers` removes the reasoning of the model from the answer, so a customer sees no line [Thought for a moment](../components/chat.md#reasoning). It also replaces the text of an error, which names the model or its server, by a sentence for customers.

### Language Model

`LLM_MODEL` names a provider and a model. It is `ollama:qwen3.5:4b` when the variable is not set. [Use a Language Model](index.md#use-a-language-model) lists the providers and their keys. The model needs tool calls, and has to read pictures for the photos.

---

## Confirmations

`cancel_order` checks the order first, and raises `ApprovalRequired` only when the shop allows the change. The run ends with an [approval](../guides/agents/approvals.md), and the tool runs again when the customer has confirmed:

```python title="examples/support_desk/agent.py:cancel"
@agent.tool
def cancel_order(ctx: RunContext[str], order_id: int) -> dict[str, Any] | str:
    """
    Cancel an order that is still being packed, and pay the price back.

    Call it as soon as the customer asks for it. The interface asks "Are you sure?".
    """
    order = _own_order(ctx, order_id)
    if problem := database.cancel_problem(order):
        return _refusal(problem)
    if not ctx.tool_call_approved:
        # The customer is asked only for an own order that can still be cancelled
        raise ApprovalRequired
    return database.cancel(ctx.deps, order_id)
```

The rules stand in `database.py` and not in the instructions, because a model can be wrong. A change locks the order, checks it again and writes in one transaction:

```python title="examples/support_desk/database.py:change"
def cancel_problem(order: dict[str, Any]) -> str:
    """
    Say why an order cannot be cancelled.

    Args:
        order (dict[str, Any]): The order.

    Returns:
        str: The reason, or an empty text when it can.
    """
    if order["status"] == "being packed":
        return ""
    return f"Order {order['id']} is {order['status']}, so it cannot be cancelled."


def cancel(email: str, order_id: int) -> dict[str, Any]:
    """
    Cancel an order that is not packed yet, and pay the price back.

    Args:
        email (str): The address that the customer has logged in with.
        order_id (int): The number of the order.

    Returns:
        dict[str, Any]: The order as it is now.

    Raises:
        ValueError: This customer has no such order, or it has left the shop.
    """
    with _opened() as db:
        order = _locked(db, email, order_id)
        if problem := cancel_problem(order):
            raise ValueError(problem)
        db.execute(
            "INSERT INTO support_desk.cancellations (order_id) VALUES (%s)",
            [str(order_id)],
        )
        _pay_back(db, order_id, order["price"], "Cancelled")
        return _order(db, email, order_id)
```

The card asks with the name of the item from the database, and with the difference in price for a swap. ag-ui-kit draws the two buttons below it, with the texts of `Labels`:

```python title="examples/support_desk/cards.py:approval"
@cards.approval("cancel_order")
def approve(arguments: dict[str, Any]) -> Card:
    """
    Ask the customer before an order is cancelled.

    Args:
        arguments (dict[str, Any]): The arguments of the call that waits.

    Returns:
        Card: The question, above the two buttons that ag-ui-kit adds.
    """
    number = arguments["order_id"]
    # The agent has checked that the order belongs to the customer
    title = f"Cancel the {database.item_of(number).lower()}?"
    return Card(
        widgets=[
            Header(text=title, subtitle=f"Order {number}"),
            Text(text="You get the whole price back."),
        ]
    )


@cards.approval("swap_order")
def approve_swap(arguments: dict[str, Any]) -> Card:
    """
    Ask the customer before an item is swapped, with the difference in the price.

    Args:
        arguments (dict[str, Any]): The arguments of the call that waits.

    Returns:
        Card: The question.
    """
    prices = {p["item"].casefold(): p["price"] for p in database.products()}
    number, new = arguments["order_id"], str(arguments["item"]).strip()
    old = database.item_of(number)
    # The agent has checked that the shop has the new item
    more = prices[new.casefold()] - prices[old.casefold()]
    text = f"You {'pay' if more > 0 else 'get back'} ${abs(more):.2f}."
    return Card(
        widgets=[
            Header(
                text=f"Swap the {old.lower()} for a {new.lower()}?",
                subtitle=f"Order {number}",
            ),
            Text(text=text if more else "The price is the same."),
        ]
    )
```

---

## Refund Form

The form for a damaged or wrong item is an [A2UI card](../guides/results-and-interfaces/agent-interfaces.md), which `refund_card` in [`refund_form.py`](#full-files) describes. The tool returns its messages. `refund_order` takes the choice from the form that the customer has sent, so the model can neither start a refund nor change its amount:

```python title="examples/support_desk/agent.py:refund"
@agent.tool
def refund_form(ctx: RunContext[str], order_id: int) -> dict[str, Any] | str:
    """Show the customer a form for a damaged or wrong item. The next message has the answers."""
    order = _own_order(ctx, order_id)
    if problem := database.refund_problem(order):
        return _refusal(problem) + _another(ctx, order)
    return {"a2ui_operations": refund_card(order)}


@agent.tool
def refund_order(ctx: RunContext[str]) -> dict[str, Any] | str:
    """Pay back what the customer chose in the form. Only after the event `refund`."""
    _, sent, text = str(_last_message(ctx)).partition("A2UI user action:\n")
    if not sent:
        # The model decides neither that money is paid back, nor how much
        raise ModelRetry("The customer has not sent the form. Call refund_form.")
    form = json.loads(text)["context"]
    try:
        return database.refund(
            ctx.deps, form["order_id"], form["choice"], form["reason"]
        )
    except ValueError as error:
        return _refusal(error)


def _last_message(ctx: RunContext[str]) -> str | Sequence[UserContent]:
    """Read what the customer has sent last: a text, or a text with photos."""
    return next(
        part.content
        for message in reversed(ctx.messages)
        if isinstance(message, ModelRequest)
        for part in reversed(message.parts)
        if isinstance(part, UserPromptPart)
    )
```

The chat runs the [catalog functions](../guides/results-and-interfaces/catalog-functions.md) of the form without the agent. `money_back` writes each choice with its amount, and `is_chosen` checks that a question is answered:

```python title="examples/support_desk/refund_form.py:functions"
@catalog_function
def money_back(price: float, choice: str) -> str:
    """Write a choice with what the customer gets back for it."""
    return (
        f"{choice.capitalize()} it and get ${price * database.SHARES[choice]:.2f} back"
    )


@catalog_function
def is_chosen(answer: str | bool | None) -> dict[str, Any]:
    """Tell whether the customer has chosen an answer, or ticked a box."""
    return {"valid": bool(answer), "message": "We need this answer."}


a2ui = A2UI(
    catalog=Catalog(
        widgets=[Header, Select, Checkbox, Button],
        functions=[money_back, is_chosen],
        id=SHOP,
    )
)
```

The button "Send" is an event for the agent, which then calls `refund_order`. The form sends no amount: `database.refund` works it out from the price and the choice.

### Forms for the Shop

The code of a voucher is for the shop and not for a language model. Its form is a card with a [PasswordInput](../components/widgets/forms/password-input.md), and the button calls a Python function of the chat:

```python title="examples/support_desk/chat.py:actions"
async def add_voucher(interaction: Interaction, session: ChatSession) -> None:
    """
    Add a voucher to the credit of the customer. The model never sees the code.

    Args:
        interaction (Interaction): The click, with the code.
        session (ChatSession): The chat.
    """
    code = interaction.values["code"]
    try:
        with _for_customers():
            dollars = database.redeem(CUSTOMERS[session.user], code)
    except ValueError as error:
        await session.send(f"The shop refused my voucher: {error}")
        return
    await session.send(f"I added a voucher for ${dollars:.2f}.")


async def send_review(interaction: Interaction, session: ChatSession) -> None:
    """
    Keep the stars and the words for a delivery, then tell the agent.

    Args:
        interaction (Interaction): The click, with the answers.
        session (ChatSession): The chat.
    """
    stars, words = interaction.values["stars"], interaction.values["words"]
    with _for_customers():
        database.review(CUSTOMERS[session.user], interaction.value, stars, words)
    text = f": {', '.join(words)}" if words else ""
    await session.send(f"I gave the delivery {stars} of 5 stars{text}.")
```

The functions are the `actions` of the chat, by the id of the button. Only the message that they send reaches the agent. `tools_for` in `agent.py` offers the model no tool for such a message, so it thanks the customer and opens no second form.

The options of the chat are the same for the web and the terminal. They hold these actions, the [labels](../configuration/theme-and-icons.md), the limits of [attachments](../guides/chat-features/attachments.md), and the handlers that write [ratings](../guides/chat-features/web-channel.md#ratings) and [tokens](../guides/chat-features/web-channel.md#token-usage) to PostgreSQL:

```python title="examples/support_desk/chat.py:options"
def suggest(session: ChatSession) -> list[str]:
    """
    Offer the most frequent questions until the customer has written.

    Args:
        session (ChatSession): The chat.

    Returns:
        list[str]: The messages to offer.
    """
    if session.messages:
        return []
    return [
        "Where is my order?",
        "Something is wrong with my order.",
        "How much have I spent?",
    ]


def options_for(user: str) -> dict[str, Any]:
    """
    Return the options of the chat of one customer.

    Args:
        user (str): The name that the customer has logged in with.

    Returns:
        dict[str, Any]: The options, for `web.chat` and `terminal.run`.
    """
    return {
        "title": "Support",
        "user": user,
        # The agent serves this customer only
        "headers": {"X-Customer": CUSTOMERS[user]},
        "cards": cards,
        "a2ui": a2ui,
        "actions": {"add-voucher": add_voucher, "send-review": send_review},
        "labels": Labels(
            welcome="Hi, how can we help?",
            approve="Yes, please",
            deny="No, thank you",
            approved="You confirmed this",
            tools={
                "my_orders": "Look up your orders",
                "refund_form": "Open the form",
                "refund_order": "Pay you back",
                "show_products": "Look for other items",
                "my_spending": "Add up your orders",
                "add_photos": "Keep your photos",
                "return_rules": "Read the rules for returns",
                "voucher_form": "Open the box for the code",
                "review_form": "Ask about the delivery",
                "cancel_order": "Cancel the order",
                "swap_order": "Swap the item",
                "get_order": "Look up the order",
            },
        ),
        "attachments": Attachments(types=PHOTOS, max_size=1_000_000, max_count=3),
        "on_rating": rated,
        "on_usage": used,
        "suggestions": suggest,
    }
```

---

## Pictures

A message takes up to three photos of 1 MB each, as PNG, JPEG, GIF or WebP. `add_photos` keeps those of the customer's last message with the order:

```python title="examples/support_desk/agent.py:photo"
@agent.tool
def add_photos(ctx: RunContext[str], order_id: int) -> dict[str, Any]:
    """Keep the photos of the customer's last message with an order."""
    _own_order(ctx, order_id)
    message = _last_message(ctx)
    parts = [] if isinstance(message, str) else message
    photos = [
        (part.media_type, part.data)
        for part in parts
        if isinstance(part, BinaryContent) and part.is_image
    ]
    if not photos:
        raise ModelRetry("The last message of the customer has no photo.")
    return database.keep_photos(ctx.deps, order_id, photos)
```

One card function shows an order after five tools. It draws one photo as an `Image` and several as a `Gallery`, from the database:

```python title="examples/support_desk/cards.py:order"
@cards.tool("get_order")
@cards.tool("add_photos")
@cards.tool("cancel_order")
@cards.tool("refund_order")
@cards.tool("swap_order")
def order(details: dict[str, Any] | str) -> Card | None:
    """
    Show the way of an order, with the customer's photos and what can still be done.

    Args:
        details (dict[str, Any] | str): The order, or why there is none.

    Returns:
        Card | None: The order.
    """
    if not isinstance(details, dict):
        return None
    number = details["id"]
    steps = [("ordered", "Ordered"), ("packed", "Sent"), ("delivered", "Delivered")]
    events = [
        TimelineEvent(time=details[step], title=title, style="success")
        for step, title in steps
        if details[step]
    ]
    if details["status"] == "cancelled":
        events.append(TimelineEvent(time="Now", title="Cancelled", style="muted"))
    if details["swapped_for"]:
        text = f"A {details['swapped_for'].lower()} is on its way to you"
        events.append(TimelineEvent(time="Now", title=text, style="info"))
    if more := details["swap_costs"]:
        text = f"You {'pay' if more > 0 else 'get back'} ${abs(more):.2f}"
        events.append(TimelineEvent(time="Now", title=text, style="info"))
    if details["refunded"]:
        paid = f"${details['refunded']:.2f} is on its way to you"
        events.append(TimelineEvent(time="Now", title=paid, style="info"))
    parts: list[Any] = [
        Header(text=details["item"], subtitle=f"Order {number}"),
        Timeline(events=events),
    ]
    if photos := _photos(number):
        parts.append(photos)
    if not database.cancel_problem(details):
        value = f"Please cancel order {number}."
        parts.append(
            Actions(items=[Button(id="cancel", label="Cancel the order", value=value)])
        )
    return Card(widgets=parts)


def _photos(number: int) -> Image | Gallery | None:
    """Put the photos of the database into the card itself."""
    pictures = [
        Picture(
            url=f"data:{type_};base64,{base64.b64encode(data).decode()}",
            alt=f"Your photo {place} of order {number}",
        )
        for place, (type_, data) in enumerate(database.read_photos(number), start=1)
    ]
    if len(pictures) > 1:
        return Gallery(images=pictures)
    return Image(url=pictures[0].url, alt=pictures[0].alt) if pictures else None
```

In the other direction, `show_products` returns the names and prices of the items. The card adds their pictures from the folder `photos`, in a [Carousel](../components/widgets/layout/carousel.md):

```python title="examples/support_desk/cards.py:products"
PHOTOS = Path(__file__).parent / "photos"


@cards.tool("show_products")
def products(result: dict[str, Any] | str) -> Card | None:
    """
    Show the items of the shop in a carousel, each with a button that chooses it.

    Args:
        result (dict[str, Any] | str): The order and the items, or why there are none.

    Returns:
        Card | None: The carousel.
    """
    if not isinstance(result, dict):
        return None
    number = result["order"]["id"]
    slides: list[list[Any]] = []
    for product in result["products"]:
        name = product["item"]
        file = PHOTOS / f"{name.lower().replace(' ', '-')}.png"
        picture = base64.b64encode(file.read_bytes()).decode()
        value = f"Please swap order {number} for the {name.lower()}."
        slides.append(
            [
                Image(url=f"data:image/png;base64,{picture}", alt=name),
                Section(title=name, text=f"${product['price']:.2f}"),
                Button(id=file.stem, label="Choose", value=value),
            ]
        )
    title = f"Instead of the {result['order']['item'].lower()}"
    return Card(widgets=[Header(text=title), Carousel(slides=slides)])
```

---

## Page of the Shop

The page is a NiceGUI page of the shop. `web.chat` adds the chat in its corner with `layout="popup"`:

```python title="examples/support_desk/web.py:page"
def who_is_here() -> str | None:
    """Return the name of the login. The gallery has asked for one, so nobody is asked again."""
    return USER if IN_GALLERY else app.storage.user.get("name")


@ui.page("/")
def page() -> RedirectResponse | None:
    """Show a customer their orders, and open the support chat from the corner."""
    user = who_is_here()
    if user not in CUSTOMERS:
        return RedirectResponse("/login")

    def leave() -> None:
        app.storage.user.clear()
        ui.navigate.to("/login")

    look()
    with ui.row().classes(
        "w-full items-center gap-3 px-6 py-3 border-b border-slate-200 "
        "bg-[white] dark:bg-zinc-900 dark:border-zinc-700"
    ):
        web.draw_logo()
        ui.label(SHOP).classes("text-base font-semibold")
        ui.space()
        credit = ui.label().classes("text-sm font-medium")
        web.draw_mode_button()
        if not IN_GALLERY:
            button = ui.button("Log out", on_click=leave, color=None)
            button.props("flat dense no-caps")
            button.classes("text-blue-600 dark:text-blue-400")

    # Beside the open chat on a wide screen, and in the middle of a wider one
    with ui.column().classes("w-full max-w-xl min-[1400px]:mx-auto p-6 gap-4"):
        ui.label("Your orders").classes("text-2xl font-semibold")
        problem = ui.label("We cannot look up your orders at the moment.")
        problem.classes(_QUIET).set_visibility(False)
        orders = ui.column().classes("w-full gap-3")
    shown: list[dict[str, Any]] = []

    async def refresh() -> None:
        """Show the orders, and then what the support has changed."""
        nonlocal shown
        if who_is_here() != user:
            # The customer has logged out in another tab
            ui.navigate.to("/login")
            return
        try:
            # In a thread, so that a slow database does not stop the other pages
            dollars = await run.io_bound(database.credit, CUSTOMERS[user])
            now = await run.io_bound(database.orders_of, CUSTOMERS[user])
        except psycopg.Error:
            problem.set_visibility(True)
            return
        problem.set_visibility(False)
        credit.set_text(f"Credit ${dollars:.2f}" if dollars else "")
        if now != shown:
            shown = now
            draw(orders, now)

    ui.timer(1.0, refresh)
    # The open chat leaves the header free on a low screen
    height = "min(640px, calc(100dvh - 96px))"
    ui.query("body").style(f"--agk-panel-height: {height}")
    web.chat(AGENT, layout="popup", **options_for(user))
    return None
```

The page reads the orders every second, so a change in the chat appears in the list. A log out in one tab ends the others too. `web.draw_mode_button` draws the button for light and dark. The page follows the system of the customer until they press it, and the browser keeps their choice for both pages.

Without a login the page leads to `/login`. With the variable `AG_UI_KIT_GALLERY` it asks for none, because the gallery of ag-ui-kit has asked already. The customer is then that of `SUPPORT_DESK_USER`, and the button for the log out is left out:

```python title="examples/support_desk/web.py:login"
@ui.page("/login")
def login() -> None:
    """Ask for the name and the password. A shop asks its own login service here."""

    async def enter() -> None:
        given = f"{name.value}\n{password.value}".encode()
        if hmac.compare_digest(given, f"{USER}\n{PASSWORD}".encode()):
            app.storage.user["name"] = name.value
            ui.navigate.to("/")
            return
        button.props("loading")
        await asyncio.sleep(1)  # slows down a program that guesses
        button.props(remove="loading")
        password.props("error error-message='The name or the password is wrong.'")

    look()
    with ui.element("div").classes("absolute top-4 right-4"):
        web.draw_mode_button()
    # On a phone, the card keeps a margin
    place = "absolute-center w-[calc(100%-2rem)] max-w-sm"
    with ui.column().classes(f"{place} p-8 gap-5 {_CARD}"):
        with ui.row().classes("items-center gap-3"):
            web.draw_logo()
            ui.label(SHOP).classes("text-lg font-semibold")
        with ui.column().classes("gap-1"):
            ui.label("Log in").classes("text-2xl font-semibold")
            ui.label("See your orders and talk to us").classes(_QUIET)
        name = ui.input("Name").props("outlined autofocus").classes("w-full")
        password = ui.input("Password", password=True, password_toggle_button=True)
        password.props("outlined hide-bottom-space").classes("w-full")
        password.on("keydown.enter", enter)
        button = ui.button("Log in", on_click=enter).props("no-caps unelevated")
        button.classes("w-full h-12 rounded-lg text-base")
```

The name and the password are `user` and `password`. `SUPPORT_DESK_USER` and `SUPPORT_DESK_PASSWORD` change them, and `SUPPORT_DESK_CUSTOMER` takes the email address of another customer. `STORAGE_SECRET` keeps a login over a restart of the page. `SUPPORT_DESK_DB` takes the address of another PostgreSQL, for `load.py`, the agent and the chats. `DESFLOW_URL`, `DESFLOW_USER` and `DESFLOW_PASSWORD` name another desflow server and its login, for `load.py`.

---

## Full Files

`ag-ui-kit examples get support-desk` downloads these files, and the photos in the folder `photos`:

??? example "shop.yaml"

    ```yaml title="examples/support_desk/shop.yaml"
    # Nine and a half days of a shop, which desflow writes to PostgreSQL: its orders, and the steps of
    # each order. One packer has more to do than there is time for, so orders wait. load.py runs it,
    # and gives it the day on which it starts.
    simulation:
      sim_id: Shop
      factor: 0  # as fast as the computer allows
      random_seed: 7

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

    tasks:
      place:
        vars:
          customer:
            gen: one_of
            choices:
              - {name: Ana Souza, email: ana@example.com}
              - {name: Oskar Lind, email: oskar@example.com}
              - {name: Lena Fischer, email: lena@example.com}
              - {name: Noah Berg, email: noah@example.com}
          product:
            gen: one_of
            choices:
              - {name: Linen shirt, cents: 5200}
              - {name: Rain jacket, cents: 8900}
              - {name: Wool scarf, cents: 4800}
              - {name: Canvas bag, cents: 3100}
              - {name: Tea set, cents: 6400}
        payload:
          customer: {gen: var, name: customer, path: name}
          email: {gen: var, name: customer, path: email}
          item: {gen: var, name: product, path: name}
          cents: {gen: var, name: product, path: cents}
        next: pack
      pack:
        service: packing
        resource: packers
        payload: {status: packed}
        next: deliver
      deliver:
        service: delivery
        payload: {status: delivered}

    run: {until: 228 hours}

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

??? example "database.py"

    ```python title="examples/support_desk/database.py"
    """The PostgreSQL database of the shop, which the agent and the page of the customer both open.

    desflow writes the tables `orders` and `steps`. The other tables belong to the Support Desk.
    """

    import os
    import re
    from collections.abc import Iterator
    from contextlib import contextmanager
    from datetime import datetime
    from typing import Any

    import psycopg
    from psycopg.rows import dict_row

    # The PostgreSQL that `odctl up desflow-lite` starts
    ADDRESS = os.environ.get(
        "SUPPORT_DESK_DB", "postgresql://user:password@127.0.0.1:5432/odctl"
    )
    PROMISED_DAYS = 2
    """An order that takes longer is late."""
    RETURN_DAYS = 30
    """How long after the order a customer can ask for money back."""
    VOUCHERS = {"WELCOME10": 1000}
    """The cents behind each voucher code. A shop keeps them in a table."""

    _TABLES = """
    CREATE TABLE IF NOT EXISTS support_desk.refunds (
        order_id TEXT PRIMARY KEY, cents INTEGER NOT NULL CHECK (cents > 0),
        reason TEXT NOT NULL, paid_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS support_desk.cancellations (
        order_id TEXT PRIMARY KEY, cancelled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS support_desk.swaps (
        order_id TEXT PRIMARY KEY, item TEXT NOT NULL, cents INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS support_desk.photos (
        order_id TEXT, number INTEGER, type TEXT NOT NULL, data BYTEA NOT NULL,
        PRIMARY KEY (order_id, number)
    );
    CREATE TABLE IF NOT EXISTS support_desk.reviews (
        order_id TEXT PRIMARY KEY, stars INTEGER NOT NULL, words TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS support_desk.credits (
        email TEXT, code TEXT, cents INTEGER NOT NULL, PRIMARY KEY (email, code)
    );
    CREATE TABLE IF NOT EXISTS support_desk.ratings (
        message_id TEXT PRIMARY KEY, run_id TEXT, username TEXT, rating TEXT, comment TEXT
    );
    CREATE TABLE IF NOT EXISTS support_desk.usage (
        username TEXT PRIMARY KEY, tokens INTEGER NOT NULL
    );
    """
    # The newest second of the simulation is the present of the shop
    _NOW = """(SELECT MAX(sim_ts) FROM (SELECT sim_ts FROM support_desk.orders
        UNION ALL SELECT sim_ts FROM support_desk.steps) AS every_record)"""
    _ORDERS = f"""
    SELECT o.event_id, o.customer, o.item, o.cents, o.timestamp AS ordered,
        ({_NOW} - o.sim_ts) / 86400 AS days,
        (SELECT s.timestamp FROM support_desk.steps s
            WHERE s.event_id = o.event_id AND s.status = 'packed') AS packed,
        (SELECT s.timestamp FROM support_desk.steps s
            WHERE s.event_id = o.event_id AND s.status = 'delivered') AS delivered,
        (SELECT COUNT(*) FROM support_desk.cancellations c
            WHERE c.order_id = o.event_id) AS cancelled,
        (SELECT r.cents FROM support_desk.refunds r
            WHERE r.order_id = o.event_id) AS refunded,
        (SELECT w.item FROM support_desk.swaps w
            WHERE w.order_id = o.event_id) AS swapped_for,
        (SELECT w.cents FROM support_desk.swaps w
            WHERE w.order_id = o.event_id) AS swapped_cents
    FROM support_desk.orders o WHERE o.email = %s
    """


    @contextmanager
    def _opened() -> Iterator[psycopg.Connection[dict[str, Any]]]:
        """Open the database for one piece of work, which is written whole or not at all."""
        with psycopg.connect(ADDRESS, row_factory=dict_row, connect_timeout=3) as opened:
            yield opened


    def _one(db: Any, query: str, values: Any = ()) -> dict[str, Any]:
        """Read the one row of a query that always has one."""
        row: dict[str, Any] = db.execute(query, values).fetchone()
        return row


    def prepare() -> None:
        """
        Make the tables of the Support Desk that do not exist yet.

        Raises:
            SystemExit: PostgreSQL does not answer, or the shop has not run yet.
        """
        try:
            _make_tables()
        except psycopg.OperationalError as error:
            raise SystemExit(
                f"PostgreSQL does not answer. Start it: odctl up desflow-lite\n{error}"
            ) from error


    def _lock(db: Any) -> None:
        """Let one program at a time make the tables, until its work is written."""
        db.execute("SELECT pg_advisory_xact_lock(1001)")


    def _make_tables() -> None:
        with _opened() as db:
            # The agent and the page can start at the same moment, and one waits here
            _lock(db)
            query = "SELECT to_regclass('support_desk.orders') AS orders"
            if _one(db, query)["orders"] is None:
                raise SystemExit("There are no orders yet. Load them first: python load.py")
            db.execute(_TABLES)


    def forget_changes() -> None:
        """
        Empty the tables of the Support Desk, such as the refunds.

        Raises:
            SystemExit: PostgreSQL does not answer.
        """
        try:
            with _opened() as db:
                _lock(db)
                db.execute("CREATE SCHEMA IF NOT EXISTS support_desk")
                db.execute(_TABLES)
                for name in re.findall(r"EXISTS (\S+)", _TABLES):
                    db.execute(f"DELETE FROM {name}")
        except psycopg.OperationalError as error:
            raise SystemExit(
                f"PostgreSQL does not answer. Start it: odctl up desflow-lite\n{error}"
            ) from error


    def _read(row: dict[str, Any]) -> dict[str, Any]:
        """Turn a row into what the agent, the cards and the page read."""
        status = "being packed"
        if row["cancelled"]:
            status = "cancelled"
        elif row["delivered"]:
            status = "delivered"
        elif row["packed"]:
            status = "on its way"
        is_open = status in ("being packed", "on its way")
        # After a swap, the order costs what the new item costs
        cents = row["swapped_cents"] or row["cents"]
        return {
            "id": int(row["event_id"]),
            "customer": row["customer"],
            "item": row["item"],
            "price": cents / 100,
            "status": status,
            "is_late": is_open and row["days"] > PROMISED_DAYS,
            "ordered": _day(row["ordered"]),
            "packed": _day(row["packed"]),
            "delivered": _day(row["delivered"]),
            "days_since_order": round(float(row["days"]), 1),
            "refunded": (row["refunded"] or 0) / 100,
            "swapped_for": row["swapped_for"],
            "swap_costs": (cents - row["cents"]) / 100,
        }


    def orders_of(email: str) -> list[dict[str, Any]]:
        """
        Read the orders of one customer.

        Args:
            email (str): The address that the customer has logged in with.

        Returns:
            list[dict[str, Any]]: The orders, the newest first.
        """
        with _opened() as db:
            rows = db.execute(_ORDERS + " ORDER BY o.sim_ts DESC", [email]).fetchall()
        return [_read(row) for row in rows]


    def read_order(email: str, order_id: int) -> dict[str, Any]:
        """
        Read an order of one customer.

        Args:
            email (str): The address that the customer has logged in with.
            order_id (int): The number of the order.

        Returns:
            dict[str, Any]: The order.

        Raises:
            ValueError: This customer has no such order.
        """
        with _opened() as db:
            return _order(db, email, order_id)


    def _order(db: Any, email: str, order_id: int) -> dict[str, Any]:
        query = _ORDERS + " AND o.event_id = %s"
        row = db.execute(query, [email, str(order_id)]).fetchone()
        if row is None:
            raise ValueError(f"This customer has no order {order_id}.")
        return _read(row)


    def item_of(order_id: int) -> str:
        """
        Read what was ordered.

        Args:
            order_id (int): The number of an order that the agent has checked.

        Returns:
            str: The name of the item.
        """
        query = "SELECT item FROM support_desk.orders WHERE event_id = %s"
        with _opened() as db:
            return str(_one(db, query, [str(order_id)])["item"])


    def _day(timestamp: str | None) -> str | None:
        """Write a time of the simulation as a day, such as Mon 7 Dec."""
        if timestamp is None:
            return None
        day = datetime.fromisoformat(timestamp)
        return f"{day:%a} {day.day} {day:%b}"


    def _locked(db: Any, email: str, order_id: int) -> dict[str, Any]:
        """Read an order that no other program can change before this work is written."""
        query = "SELECT 1 FROM support_desk.orders WHERE event_id = %s FOR UPDATE"
        db.execute(query, [str(order_id)])
        return _order(db, email, order_id)


    def cancel_problem(order: dict[str, Any]) -> str:
        """
        Say why an order cannot be cancelled.

        Args:
            order (dict[str, Any]): The order.

        Returns:
            str: The reason, or an empty text when it can.
        """
        if order["status"] == "being packed":
            return ""
        return f"Order {order['id']} is {order['status']}, so it cannot be cancelled."


    def cancel(email: str, order_id: int) -> dict[str, Any]:
        """
        Cancel an order that is not packed yet, and pay the price back.

        Args:
            email (str): The address that the customer has logged in with.
            order_id (int): The number of the order.

        Returns:
            dict[str, Any]: The order as it is now.

        Raises:
            ValueError: This customer has no such order, or it has left the shop.
        """
        with _opened() as db:
            order = _locked(db, email, order_id)
            if problem := cancel_problem(order):
                raise ValueError(problem)
            db.execute(
                "INSERT INTO support_desk.cancellations (order_id) VALUES (%s)",
                [str(order_id)],
            )
            _pay_back(db, order_id, order["price"], "Cancelled")
            return _order(db, email, order_id)


    SHARES = {"return": 1.0, "keep": 0.5}
    """What a customer gets back, who returns an item or keeps it."""


    def refund_problem(order: dict[str, Any]) -> str:
        """
        Say why nothing can be paid back for an order.

        Args:
            order (dict[str, Any]): The order.

        Returns:
            str: The reason, or an empty text when it can.
        """
        if order["refunded"]:
            return f"${order['refunded']:.2f} of order {order['id']} is already paid back."
        if order["swapped_for"]:
            return f"Order {order['id']} is already swapped."
        if order["status"] != "delivered":
            return f"Order {order['id']} is {order['status']}, and not delivered."
        if order["days_since_order"] > RETURN_DAYS:
            return f"Order {order['id']} is older than {RETURN_DAYS} days."
        return ""


    def refund(email: str, order_id: int, choice: str, reason: str) -> dict[str, Any]:
        """
        Pay back the price of an item that comes back, or a half of one that is kept.

        Args:
            email (str): The address that the customer has logged in with.
            order_id (int): The number of the order.
            choice (str): `return` or `keep`.
            reason (str): What is wrong with the item.

        Returns:
            dict[str, Any]: The order as it is now.

        Raises:
            ValueError: This customer has no such order, or nothing can be paid back.
        """
        with _opened() as db:
            order = _locked(db, email, order_id)
            if problem := refund_problem(order):
                raise ValueError(problem)
            _pay_back(db, order_id, order["price"] * SHARES[choice], reason)
            return _order(db, email, order_id)


    def products() -> list[dict[str, Any]]:
        """
        List what the shop sells, by what its customers have ordered.

        Returns:
            list[dict[str, Any]]: The name and the price of each item.
        """
        query = "SELECT DISTINCT item, cents FROM support_desk.orders ORDER BY item"
        with _opened() as db:
            rows = db.execute(query).fetchall()
        return [{"item": row["item"], "price": row["cents"] / 100} for row in rows]


    def find_product(name: str) -> dict[str, Any] | None:
        """
        Find an item of the shop by its name, in capital or small letters.

        Args:
            name (str): The name, as the customer or the model writes it.

        Returns:
            dict[str, Any] | None: The name and the price, or None when there is none.
        """
        wanted = name.strip().casefold()
        return next((p for p in products() if p["item"].casefold() == wanted), None)


    def swap_problem(order: dict[str, Any], item: str) -> str:
        """
        Say why an order cannot be swapped for an item.

        Args:
            order (dict[str, Any]): The order.
            item (str): The name of the new item.

        Returns:
            str: The reason, or an empty text when it can.
        """
        if problem := refund_problem(order):
            return problem
        found = find_product(item)
        if found is None or found["item"] == order["item"]:
            return f"{item} is not one of the other items of the shop."
        return ""


    def swap(email: str, order_id: int, item: str) -> dict[str, Any]:
        """
        Send another item in place of a delivered one.

        Args:
            email (str): The address that the customer has logged in with.
            order_id (int): The number of the order.
            item (str): The name of the new item.

        Returns:
            dict[str, Any]: The order as it is now.

        Raises:
            ValueError: This customer has no such order, or it cannot be swapped.
        """
        with _opened() as db:
            order = _locked(db, email, order_id)
            product = find_product(item)
            problem = swap_problem(order, item)
            if problem or product is None:
                raise ValueError(problem)
            db.execute(
                "INSERT INTO support_desk.swaps (order_id, item, cents) VALUES (%s, %s, %s)",
                [str(order_id), product["item"], round(product["price"] * 100)],
            )
            return _order(db, email, order_id)


    def _pay_back(db: Any, order_id: int, amount: float, reason: str) -> None:
        db.execute(
            "INSERT INTO support_desk.refunds (order_id, cents, reason) VALUES (%s, %s, %s)",
            [str(order_id), round(amount * 100), reason],
        )


    def keep_photos(
        email: str, order_id: int, photos: list[tuple[str, bytes]]
    ) -> dict[str, Any]:
        """
        Keep the photos of a customer with an order, in place of earlier ones.

        Args:
            email (str): The address that the customer has logged in with.
            order_id (int): The number of the order.
            photos (list[tuple[str, bytes]]): The type of each, such as `image/png`, and its
                content.

        Returns:
            dict[str, Any]: The order.

        Raises:
            ValueError: This customer has no such order.
        """
        with _opened() as db:
            order = _locked(db, email, order_id)
            db.execute(
                "DELETE FROM support_desk.photos WHERE order_id = %s", [str(order_id)]
            )
            for number, (type_, data) in enumerate(photos):
                db.execute(
                    "INSERT INTO support_desk.photos VALUES (%s, %s, %s, %s)",
                    [str(order_id), number, type_, data],
                )
            return order


    def read_photos(order_id: int) -> list[tuple[str, bytes]]:
        """
        Read the photos of an order.

        Args:
            order_id (int): The number of an order that the agent has checked.

        Returns:
            list[tuple[str, bytes]]: The type and the content of each.
        """
        query = (
            "SELECT type, data FROM support_desk.photos WHERE order_id = %s ORDER BY number"
        )
        with _opened() as db:
            rows = db.execute(query, [str(order_id)]).fetchall()
        return [(row["type"], bytes(row["data"])) for row in rows]


    def review(email: str, order_id: int, stars: int, words: list[str]) -> None:
        """
        Keep what a customer thinks of a delivery, in place of an earlier review.

        Args:
            email (str): The address that the customer has logged in with.
            order_id (int): The number of the order.
            stars (int): From 1 to 5.
            words (list[str]): What stood out.
        """
        with _opened() as db:
            _locked(db, email, order_id)
            db.execute(
                "INSERT INTO support_desk.reviews VALUES (%s, %s, %s) ON CONFLICT (order_id) "
                "DO UPDATE SET stars = excluded.stars, words = excluded.words",
                [str(order_id), stars, ", ".join(words)],
            )


    def redeem(email: str, code: str) -> float:
        """
        Add the value of a voucher to the credit of a customer. Each code counts once.

        Args:
            email (str): The address that the customer has logged in with.
            code (str): The code of the voucher.

        Returns:
            float: The dollars that the voucher is worth.

        Raises:
            ValueError: There is no such code, or the customer has used it.
        """
        code = code.strip().upper()
        if code not in VOUCHERS:
            raise ValueError("This code is not valid.")
        with _opened() as db:
            added = db.execute(
                "INSERT INTO support_desk.credits VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                [email, code, VOUCHERS[code]],
            )
            if added.rowcount == 0:
                raise ValueError("This code is used already.")
        return VOUCHERS[code] / 100


    def credit(email: str) -> float:
        """
        Read what a customer has left from vouchers.

        Args:
            email (str): The address that the customer has logged in with.

        Returns:
            float: The dollars.
        """
        query = "SELECT SUM(cents) AS cents FROM support_desk.credits WHERE email = %s"
        with _opened() as db:
            return int(_one(db, query, [email])["cents"] or 0) / 100


    def rate(
        message_id: str, run_id: str | None, user: str, rating: str | None, comment: str
    ) -> None:
        """
        Keep what a customer thinks of an answer. A rating that is taken back goes.

        Args:
            message_id (str): The id of the answer.
            run_id (str | None): The run that wrote it.
            user (str): The name of the user.
            rating (str | None): `up`, `down` or None.
            comment (str): What was wrong, or an empty text.
        """
        with _opened() as db:
            db.execute(
                "DELETE FROM support_desk.ratings WHERE message_id = %s", [message_id]
            )
            if rating is not None:
                db.execute(
                    "INSERT INTO support_desk.ratings VALUES (%s, %s, %s, %s, %s)",
                    [message_id, run_id, user, rating, comment],
                )


    def count_tokens(user: str, tokens: int) -> None:
        """
        Add the tokens of a run to those of its user.

        Args:
            user (str): The name of the user.
            tokens (int): The tokens of the run.
        """
        with _opened() as db:
            db.execute(
                "INSERT INTO support_desk.usage VALUES (%s, %s) ON CONFLICT (username) "
                "DO UPDATE SET tokens = usage.tokens + excluded.tokens",
                [user, tokens],
            )
    ```

??? example "load.py"

    ```python title="examples/support_desk/load.py"
    """Loads the orders of the shop, as if today were the last day of the simulation.

    It takes back what the Support Desk has changed, so a second start gives the first orders again.
    desflow and PostgreSQL have to run: python load.py
    """

    import os
    import time
    from datetime import datetime, timedelta
    from pathlib import Path
    from typing import Any

    import httpx

    import database

    # The desflow server that `odctl up desflow-lite` starts
    URL = os.environ.get("DESFLOW_URL", "http://127.0.0.1:8090").rstrip("/")
    LOGIN = (
        os.environ.get("DESFLOW_USER", "user"),
        os.environ.get("DESFLOW_PASSWORD", "password"),
    )
    MODEL = Path(__file__).with_name("shop.yaml")
    NAME = "support-desk"
    """The name of the simulation on the server."""
    LONGEST = 60
    """The seconds after which the server has failed. The run takes about two."""

    _ACTIVE = {"queued", "starting", "running", "stopping"}


    def start_of(now: datetime) -> datetime:
        """
        Choose the start of the simulation, whose last orders come nine days later.

        Args:
            now (datetime): The present.

        Returns:
            datetime: 08:00 on the ninth day before today.
        """
        return now.replace(hour=8, minute=0, second=0, microsecond=0) - timedelta(days=9)


    def _ask(api: httpx.Client, method: str, path: str, **body: Any) -> Any:
        answer = api.request(method, path, **body)
        if answer.is_error:
            raise SystemExit(f"The desflow server refuses {method} {path}: {answer.text}")
        return answer.json()


    def _wait(api: httpx.Client, path: str, field: str, going_on: set[str]) -> Any:
        """Ask again until the field has another value than those of work that goes on."""
        end = time.monotonic() + LONGEST
        while (found := _ask(api, "GET", path))[field] in going_on:
            if time.monotonic() > end:
                raise SystemExit(
                    f"The desflow server did not end within {LONGEST} seconds."
                )
            time.sleep(0.2)
        return found


    def load(now: datetime) -> None:
        """
        Upload the model to the desflow server, run it, and wait until the orders are written.

        Args:
            now (datetime): The present.

        Raises:
            SystemExit: PostgreSQL or the server does not answer, or the run failed.
        """
        database.forget_changes()
        with httpx.Client(base_url=f"{URL}/api/v1", auth=LOGIN, timeout=30) as api:
            files = [("files", (MODEL.name, MODEL.read_bytes()))]
            _ask(api, "PUT", f"/sims/{NAME}", files=files)
            sim = _wait(api, f"/sims/{NAME}", "parse_status", {"pending"})
            if sim["parse_status"] != "ok":
                raise SystemExit(f"The server cannot read {MODEL.name}: {sim}")
            order = {"simulation": NAME, "logical_start_time": start_of(now).isoformat()}
            run = _ask(api, "POST", "/runs", json=order)
            path = f"/runs/{run['run_id']}"
            try:
                run = _wait(api, path, "status", _ACTIVE)
            except SystemExit:
                # It would write its rows between those of the next run
                api.post(f"{path}/stop")
                raise
            if run["status"] != "finished":
                raise SystemExit(f"The run {run['status']}: {run['error']}")


    if __name__ == "__main__":
        try:
            load(datetime.now())
        except httpx.HTTPError as error:
            raise SystemExit(
                f"The desflow server does not answer at {URL}. "
                f"Start it: odctl up desflow-lite\n{error}"
            ) from error
        print("The orders are loaded.")
    ```

??? example "agent.py"

    ```python title="examples/support_desk/agent.py"
    """The Support Desk: helps a customer of a shop with their own orders.

    Run it with: python agent.py
    """

    import json
    import os
    import re
    from collections.abc import AsyncIterator, Sequence
    from typing import Any

    import uvicorn
    from ag_ui.core import BaseEvent, RunErrorEvent
    from pydantic_ai import (
        Agent,
        ApprovalRequired,
        BinaryContent,
        DeferredToolRequests,
        RunContext,
        UsageLimits,
    )
    from pydantic_ai.capabilities import PrepareTools
    from pydantic_ai.conversation_store import InMemoryConversationStore
    from pydantic_ai.exceptions import ModelRetry
    from pydantic_ai.messages import ModelRequest, UserContent, UserPromptPart
    from pydantic_ai.tools import ToolDefinition
    from pydantic_ai.ui.ag_ui import AGUIAdapter
    from starlette.applications import Starlette
    from starlette.requests import Request
    from starlette.responses import PlainTextResponse, Response
    from starlette.routing import Route

    import database
    from model import language_model
    from refund_form import refund_card

    # What the forms of the shop send, which `chat.py` writes. The shop has done the work
    REPORTS = ("I added a voucher", "The shop refused my voucher", "I gave the delivery")


    def tools_for(
        ctx: RunContext[str], tools: list[ToolDefinition]
    ) -> list[ToolDefinition]:
        """Offer no tool after a form of the shop, so that no second form opens."""
        return [] if str(_last_message(ctx)).startswith(REPORTS) else tools


    agent = Agent(
        language_model(),
        name="support_desk",
        # The email address of the customer, which every tool reads and no message can change
        deps_type=str,
        # DeferredToolRequests lets a run end with a question for the customer
        output_type=[str, DeferredToolRequests],
        capabilities=[PrepareTools(tools_for)],
        instructions=(
            "You are the support of an online shop and talk to a customer. Be friendly and "
            "brief: one or two sentences, without a list. The interface shows the result of "
            "each tool as a card, so never repeat its values. Call the tool at once, and "
            "never ask for a confirmation, because the interface does that. An order that is "
            "on its way has not arrived, also when it is late.\n"
            "Which tool:\n"
            "- Where is my order: my_orders\n"
            "- One order: get_order\n"
            "- Cancel an order: cancel_order\n"
            "- Damaged or wrong item: add_photos if the message has a photo, then "
            "refund_form at once\n"
            "- The event `refund`: refund_order\n"
            "- Another item in its place: show_products, and after the choice swap_order\n"
            "- What they have spent: my_spending\n"
            "- The rules for returns: return_rules\n"
            '- "I have a voucher": voucher_form at once. Never ask for the code\n'
            '- "I added a voucher" or "I gave the delivery stars": only thank them\n'
            '- "My order arrived, thank you": review_form at once, for an order that has '
            "arrived"
        ),
    )


    @agent.instructions
    def who_is_here(ctx: RunContext[str]) -> str:
        """Tell the model about the customer, so that nobody has to give a name or a number."""
        orders = database.orders_of(ctx.deps)
        lines = [
            f"{o['id']}: {o['item']}, ordered {o['ordered']}, "
            f"{'late, ' * o['is_late']}{o['status']}"
            for o in reversed(orders)
        ]
        name = orders[0]["customer"] if orders else "a new customer"
        credit = database.credit(ctx.deps)
        rest = f", with ${credit:.2f} of credit for the next order" if credit else ""
        return (
            f"The customer is {name}{rest}. Their orders, from the first to the last: "
            f"{'; '.join(lines)}"
        )


    @agent.tool
    def my_orders(ctx: RunContext[str]) -> list[dict[str, Any]]:
        """Show the customer the orders that have not arrived yet."""
        arrived = ("delivered", "cancelled")
        return [o for o in database.orders_of(ctx.deps) if o["status"] not in arrived]


    @agent.tool
    def get_order(ctx: RunContext[str], order_id: int) -> dict[str, Any]:
        """Show the customer one of their orders, with its way so far."""
        return _own_order(ctx, order_id)


    def _own_order(ctx: RunContext[str], order_id: int) -> dict[str, Any]:
        """Read an order of the customer. The order of somebody else does not exist here."""
        try:
            return database.read_order(ctx.deps, order_id)
        except ValueError as error:
            raise ModelRetry(str(error)) from error


    def _refusal(problem: str | ValueError) -> str:
        """Say why the shop does not allow something. Another call would not change it."""
        return f"The shop does not allow it: {problem} Explain it to the customer."


    def _another(ctx: RunContext[str], order: dict[str, Any]) -> str:
        """Name an order of the same item, when the customer can mean that one too."""
        for other in database.orders_of(ctx.deps):
            if other["item"] == order["item"] and not database.refund_problem(other):
                return f" Unless they mean order {other['id']}, the same item: call the tool with it."
        return ""


    @agent.tool
    def cancel_order(ctx: RunContext[str], order_id: int) -> dict[str, Any] | str:
        """
        Cancel an order that is still being packed, and pay the price back.

        Call it as soon as the customer asks for it. The interface asks "Are you sure?".
        """
        order = _own_order(ctx, order_id)
        if problem := database.cancel_problem(order):
            return _refusal(problem)
        if not ctx.tool_call_approved:
            # The customer is asked only for an own order that can still be cancelled
            raise ApprovalRequired
        return database.cancel(ctx.deps, order_id)


    @agent.tool
    def refund_form(ctx: RunContext[str], order_id: int) -> dict[str, Any] | str:
        """Show the customer a form for a damaged or wrong item. The next message has the answers."""
        order = _own_order(ctx, order_id)
        if problem := database.refund_problem(order):
            return _refusal(problem) + _another(ctx, order)
        return {"a2ui_operations": refund_card(order)}


    @agent.tool
    def refund_order(ctx: RunContext[str]) -> dict[str, Any] | str:
        """Pay back what the customer chose in the form. Only after the event `refund`."""
        _, sent, text = str(_last_message(ctx)).partition("A2UI user action:\n")
        if not sent:
            # The model decides neither that money is paid back, nor how much
            raise ModelRetry("The customer has not sent the form. Call refund_form.")
        form = json.loads(text)["context"]
        try:
            return database.refund(
                ctx.deps, form["order_id"], form["choice"], form["reason"]
            )
        except ValueError as error:
            return _refusal(error)


    def _last_message(ctx: RunContext[str]) -> str | Sequence[UserContent]:
        """Read what the customer has sent last: a text, or a text with photos."""
        return next(
            part.content
            for message in reversed(ctx.messages)
            if isinstance(message, ModelRequest)
            for part in reversed(message.parts)
            if isinstance(part, UserPromptPart)
        )


    @agent.tool
    def show_products(ctx: RunContext[str], order_id: int) -> dict[str, Any] | str:
        """Show the customer the items that a delivered order can be swapped for."""
        order = _own_order(ctx, order_id)
        if problem := database.refund_problem(order):
            return _refusal(problem) + _another(ctx, order)
        others = [p for p in database.products() if p["item"] != order["item"]]
        return {"order": order, "products": others}


    @agent.tool
    def swap_order(ctx: RunContext[str], order_id: int, item: str) -> dict[str, Any] | str:
        """Send the item that the customer chose, in place of a delivered order."""
        order = _own_order(ctx, order_id)
        if problem := database.swap_problem(order, item):
            return _refusal(problem)
        words = re.findall(r"\w+", str(_last_message(ctx)).casefold())
        if not set(words) & set(item.casefold().split()):
            # The model may not choose in the place of the customer
            return "The customer has not chosen an item yet. Ask which one they would like."
        if not ctx.tool_call_approved:
            raise ApprovalRequired
        try:
            return database.swap(ctx.deps, order_id, item)
        except ValueError as error:
            return _refusal(error)


    @agent.tool
    def my_spending(ctx: RunContext[str]) -> dict[str, Any]:
        """Show the customer what they have spent, for each item."""
        orders = [o for o in database.orders_of(ctx.deps) if o["status"] != "cancelled"]
        items: dict[str, float] = {}
        for order in orders:
            item = order["swapped_for"] or order["item"]
            items[item] = items.get(item, 0) + order["price"]
        return {
            "items": [{"item": item, "spent": spent} for item, spent in items.items()],
            "spent": sum(items.values()),
            "orders": len(orders),
            "refunded": sum(order["refunded"] for order in orders),
        }


    @agent.tool_plain
    def voucher_form() -> str:
        """Show the customer the box for the code of a voucher."""
        return "The box for the code is open, above your next message."


    @agent.tool
    def review_form(ctx: RunContext[str], order_id: int) -> dict[str, Any] | str:
        """Ask the customer how the delivery of an order was."""
        order = _own_order(ctx, order_id)
        if order["status"] != "delivered":
            orders = database.orders_of(ctx.deps)
            arrived = [str(o["id"]) for o in orders if o["status"] == "delivered"]
            raise ModelRetry(
                f"Order {order_id} is {order['status']}. These orders have arrived: "
                f"{', '.join(arrived) or 'none'}."
            )
        return order | {"form": "It is open. Thank the customer, and call no other tool."}


    RULES = f"""
    - You have **{database.RETURN_DAYS} days** after the order to send an item back.
    - A **damaged or wrong item** can stay with you, and you get half the price back.
    - We send the **label** for the parcel by email. The return costs you nothing.
    """


    @agent.tool
    def return_rules(ctx: RunContext[str]) -> dict[str, Any]:
        """Show the customer the rules for returns, and which orders they can send back."""
        orders = database.orders_of(ctx.deps)
        allowed = [order for order in orders if not database.refund_problem(order)]
        return {"rules": RULES.strip(), "orders": allowed}


    @agent.tool
    def add_photos(ctx: RunContext[str], order_id: int) -> dict[str, Any]:
        """Keep the photos of the customer's last message with an order."""
        _own_order(ctx, order_id)
        message = _last_message(ctx)
        parts = [] if isinstance(message, str) else message
        photos = [
            (part.media_type, part.data)
            for part in parts
            if isinstance(part, BinaryContent) and part.is_image
        ]
        if not photos:
            raise ModelRetry("The last message of the customer has no photo.")
        return database.keep_photos(ctx.deps, order_id, photos)


    # Keeps the messages of each thread on this side. An approval then continues from the
    # call that the agent really made, and not from what a client sends back.
    conversations = InMemoryConversationStore()


    # A run is stopped after this many requests to the model, which could call tools forever
    MOST_REQUESTS = 10


    async def for_customers(events: AsyncIterator[BaseEvent]) -> AsyncIterator[BaseEvent]:
        """Leave out what the model thinks, and the text of an error."""
        async for event in events:
            if isinstance(event, RunErrorEvent):
                print(f"The run failed: {event.message}")
                text = "Something went wrong on our side. Please try again."
                yield event.model_copy(update={"message": text})
            elif not event.type.value.startswith("REASONING"):
                yield event


    async def run(request: Request) -> Response:
        """Answer one AG-UI run for the customer that the web page has logged in."""
        # Only the shop's own server reaches this port. Elsewhere, take a signed token
        customer = request.headers.get("x-customer")
        if not customer:
            return PlainTextResponse("x-customer is missing", 401)
        adapter = await AGUIAdapter.from_request(
            request,
            agent=agent,
            conversation_store=conversations,
            conversation_scope=customer,
            include_usage=True,
        )
        # The store counts the requests of the whole conversation
        thread = await conversations.load(adapter.run_input.thread_id, scope=customer)
        before = thread.usage.requests if thread else 0
        limits = UsageLimits(request_limit=before + MOST_REQUESTS)
        events = adapter.run_stream(deps=customer, usage_limits=limits)
        return adapter.streaming_response(for_customers(events))


    app = Starlette(routes=[Route("/", run, methods=["POST"])])

    if __name__ == "__main__":
        database.prepare()
        port = int(os.environ.get("AGENT_PORT", "8000"))
        uvicorn.run(app, host="127.0.0.1", port=port)
    ```

??? example "model.py"

    ```python title="examples/support_desk/model.py"
    """The language model of this example."""

    import os

    from pydantic_ai.models import Model, infer_model

    DEFAULT = "ollama:qwen3.5:4b"


    def language_model() -> Model:
        """
        Build the model that the variable `LLM_MODEL` names.

        Returns:
            Model: The model of a provider, such as `ollama:qwen3.5:4b`, `openai:gpt-5` or
                `anthropic:claude-sonnet-5-6`.
        """
        os.environ.setdefault("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1")
        return infer_model(os.environ.get("LLM_MODEL") or DEFAULT)
    ```

??? example "refund_form.py"

    ```python title="examples/support_desk/refund_form.py"
    """The form for a damaged or wrong item: the card of the agent, and the functions that it calls.

    The agent sends the card as A2UI. The functions run in the program of the chat.
    """

    from typing import Any

    import database
    from ag_ui_kit import (
        A2UI,
        Button,
        Catalog,
        Checkbox,
        Header,
        Select,
        catalog_function,
    )

    SHOP = "https://shop.example.com/a2ui/v1"
    _REASONS = ["Damaged", "Wrong item", "Does not fit"]


    @catalog_function
    def money_back(price: float, choice: str) -> str:
        """Write a choice with what the customer gets back for it."""
        return (
            f"{choice.capitalize()} it and get ${price * database.SHARES[choice]:.2f} back"
        )


    @catalog_function
    def is_chosen(answer: str | bool | None) -> dict[str, Any]:
        """Tell whether the customer has chosen an answer, or ticked a box."""
        return {"valid": bool(answer), "message": "We need this answer."}


    a2ui = A2UI(
        catalog=Catalog(
            widgets=[Header, Select, Checkbox, Button],
            functions=[money_back, is_chosen],
            id=SHOP,
        )
    )


    def refund_card(order: dict[str, Any]) -> list[dict[str, Any]]:
        """
        Describe the form for an order as A2UI.

        Args:
            order (dict[str, Any]): The order.

        Returns:
            list[dict[str, Any]]: The messages that draw the form.
        """
        reason, choice = {"@path": "/reason"}, {"@path": "/choice"}
        agreed = {"@path": "/agreed"}
        components = [
            {
                "id": "root",
                "component": "Card",
                "widgets": ["title", "reason", "choice", "rules", "send"],
            },
            {
                "id": "title",
                "component": "Header",
                "text": order["item"],
                "subtitle": f"Order {order['id']}, delivered {order['delivered']}",
            },
            {
                "id": "reason",
                "component": "Select",
                "label": "What is wrong?",
                "options": [{"label": reason, "value": reason} for reason in _REASONS],
                "look": "list",
                "value": reason,
                "@checks": [
                    {"condition": {"@call": "is_chosen", "args": {"answer": reason}}}
                ],
            },
            {
                "id": "choice",
                "component": "Select",
                "label": "What would you like?",
                "options": [
                    {
                        "label": {
                            "@call": "money_back",
                            "args": {"price": order["price"], "choice": key},
                        },
                        "value": key,
                    }
                    for key in database.SHARES
                ],
                "look": "list",
                "value": choice,
            },
            {
                "id": "rules",
                "component": "Checkbox",
                "label": "I agree to the rules for returns",
                "value": agreed,
                "@checks": [
                    {"condition": {"@call": "is_chosen", "args": {"answer": agreed}}}
                ],
            },
            {
                "id": "send",
                "component": "Button",
                "label": "Send",
                "style": "primary",
                "action": {
                    "event": {
                        "name": "refund",
                        "context": {
                            "order_id": order["id"],
                            "choice": choice,
                            "reason": reason,
                        },
                    }
                },
            },
        ]
        surface = {"surfaceId": f"refund-{order['id']}"}
        data = {"reason": None, "choice": "return", "agreed": False}
        return [
            {"version": "1.0", "createSurface": {**surface, "catalogId": SHOP}},
            {"version": "1.0", "updateComponents": {**surface, "components": components}},
            {"version": "1.0", "updateDataModel": {**surface, "value": data}},
        ]
    ```

??? example "cards.py"

    ```python title="examples/support_desk/cards.py"
    """The cards of the Support Desk, which the web page and the terminal both use."""

    import base64
    from pathlib import Path
    from typing import Any, Literal

    import database
    from ag_ui_kit import (
        Actions,
        BarChart,
        Button,
        Card,
        Carousel,
        ComponentRegistry,
        Divider,
        Gallery,
        Header,
        Image,
        Markdown,
        Metric,
        Metrics,
        PasswordInput,
        Picture,
        Rating,
        Section,
        Table,
        TagsInput,
        Text,
        Timeline,
        TimelineEvent,
    )

    BadgeLook = Literal["muted", "info", "success", "warning", "danger"]
    cards = ComponentRegistry()
    _BADGES: dict[str, BadgeLook] = {
        "being packed": "info",
        "on its way": "info",
        "late": "warning",
        "delivered": "success",
        "cancelled": "muted",
    }


    @cards.tool("my_orders")
    def my_orders(orders: list[dict[str, Any]]) -> Card:
        """
        Show the orders that have not arrived.

        Args:
            orders (list[dict[str, Any]]): The result of `my_orders`.

        Returns:
            Card: The table, or a line that says that everything has arrived.
        """
        if not orders:
            return Card(widgets=[Text(text="All your orders have arrived.")])
        rows = [order | {"status": status_of(order)} for order in orders]
        columns = {"item": "Item", "ordered": "Ordered", "status": "Status"}
        return Card(
            widgets=[
                Header(text="On the way to you"),
                Table.from_records(rows, columns=columns, badges=_BADGES),
            ]
        )


    def status_of(order: dict[str, Any]) -> str:
        """
        Say how far an order is, in one word where the customer has to wait.

        Args:
            order (dict[str, Any]): The order.

        Returns:
            str: The status, or `late`.
        """
        return "late" if order["is_late"] else str(order["status"])


    @cards.tool("get_order")
    @cards.tool("add_photos")
    @cards.tool("cancel_order")
    @cards.tool("refund_order")
    @cards.tool("swap_order")
    def order(details: dict[str, Any] | str) -> Card | None:
        """
        Show the way of an order, with the customer's photos and what can still be done.

        Args:
            details (dict[str, Any] | str): The order, or why there is none.

        Returns:
            Card | None: The order.
        """
        if not isinstance(details, dict):
            return None
        number = details["id"]
        steps = [("ordered", "Ordered"), ("packed", "Sent"), ("delivered", "Delivered")]
        events = [
            TimelineEvent(time=details[step], title=title, style="success")
            for step, title in steps
            if details[step]
        ]
        if details["status"] == "cancelled":
            events.append(TimelineEvent(time="Now", title="Cancelled", style="muted"))
        if details["swapped_for"]:
            text = f"A {details['swapped_for'].lower()} is on its way to you"
            events.append(TimelineEvent(time="Now", title=text, style="info"))
        if more := details["swap_costs"]:
            text = f"You {'pay' if more > 0 else 'get back'} ${abs(more):.2f}"
            events.append(TimelineEvent(time="Now", title=text, style="info"))
        if details["refunded"]:
            paid = f"${details['refunded']:.2f} is on its way to you"
            events.append(TimelineEvent(time="Now", title=paid, style="info"))
        parts: list[Any] = [
            Header(text=details["item"], subtitle=f"Order {number}"),
            Timeline(events=events),
        ]
        if photos := _photos(number):
            parts.append(photos)
        if not database.cancel_problem(details):
            value = f"Please cancel order {number}."
            parts.append(
                Actions(items=[Button(id="cancel", label="Cancel the order", value=value)])
            )
        return Card(widgets=parts)


    def _photos(number: int) -> Image | Gallery | None:
        """Put the photos of the database into the card itself."""
        pictures = [
            Picture(
                url=f"data:{type_};base64,{base64.b64encode(data).decode()}",
                alt=f"Your photo {place} of order {number}",
            )
            for place, (type_, data) in enumerate(database.read_photos(number), start=1)
        ]
        if len(pictures) > 1:
            return Gallery(images=pictures)
        return Image(url=pictures[0].url, alt=pictures[0].alt) if pictures else None


    @cards.approval("cancel_order")
    def approve(arguments: dict[str, Any]) -> Card:
        """
        Ask the customer before an order is cancelled.

        Args:
            arguments (dict[str, Any]): The arguments of the call that waits.

        Returns:
            Card: The question, above the two buttons that ag-ui-kit adds.
        """
        number = arguments["order_id"]
        # The agent has checked that the order belongs to the customer
        title = f"Cancel the {database.item_of(number).lower()}?"
        return Card(
            widgets=[
                Header(text=title, subtitle=f"Order {number}"),
                Text(text="You get the whole price back."),
            ]
        )


    @cards.approval("swap_order")
    def approve_swap(arguments: dict[str, Any]) -> Card:
        """
        Ask the customer before an item is swapped, with the difference in the price.

        Args:
            arguments (dict[str, Any]): The arguments of the call that waits.

        Returns:
            Card: The question.
        """
        prices = {p["item"].casefold(): p["price"] for p in database.products()}
        number, new = arguments["order_id"], str(arguments["item"]).strip()
        old = database.item_of(number)
        # The agent has checked that the shop has the new item
        more = prices[new.casefold()] - prices[old.casefold()]
        text = f"You {'pay' if more > 0 else 'get back'} ${abs(more):.2f}."
        return Card(
            widgets=[
                Header(
                    text=f"Swap the {old.lower()} for a {new.lower()}?",
                    subtitle=f"Order {number}",
                ),
                Text(text=text if more else "The price is the same."),
            ]
        )


    PHOTOS = Path(__file__).parent / "photos"


    @cards.tool("show_products")
    def products(result: dict[str, Any] | str) -> Card | None:
        """
        Show the items of the shop in a carousel, each with a button that chooses it.

        Args:
            result (dict[str, Any] | str): The order and the items, or why there are none.

        Returns:
            Card | None: The carousel.
        """
        if not isinstance(result, dict):
            return None
        number = result["order"]["id"]
        slides: list[list[Any]] = []
        for product in result["products"]:
            name = product["item"]
            file = PHOTOS / f"{name.lower().replace(' ', '-')}.png"
            picture = base64.b64encode(file.read_bytes()).decode()
            value = f"Please swap order {number} for the {name.lower()}."
            slides.append(
                [
                    Image(url=f"data:image/png;base64,{picture}", alt=name),
                    Section(title=name, text=f"${product['price']:.2f}"),
                    Button(id=file.stem, label="Choose", value=value),
                ]
            )
        title = f"Instead of the {result['order']['item'].lower()}"
        return Card(widgets=[Header(text=title), Carousel(slides=slides)])


    @cards.tool("return_rules")
    def rules(result: dict[str, Any]) -> Card:
        """
        Show the rules for returns, and the orders of the customer that they still cover.

        Args:
            result (dict[str, Any]): The result of `return_rules`.

        Returns:
            Card: The rules, a line, and a button for each order.
        """
        parts: list[Any] = [
            Header(text="Returns"),
            Markdown(text=result["rules"]),
            Divider(),
        ]
        if not result["orders"]:
            parts.append(Text(text="You have no order that can go back."))
        for order in result["orders"]:
            text = f"Order {order['id']}, delivered {order['delivered']}"
            value = f"I want to send back order {order['id']}."
            button = Button(id=f"return-{order['id']}", label="Send back", value=value)
            parts += [Section(title=order["item"], text=text), button]
        return Card(widgets=parts)


    @cards.tool("voucher_form")
    def voucher(_: str) -> Card:
        """
        Ask for the code of a voucher, which goes to the shop and not to the model.

        Args:
            _ (str): The result of `voucher_form`, which holds nothing to show.

        Returns:
            Card: The box and its button.
        """
        return Card(
            widgets=[
                Header(text="Add a voucher"),
                PasswordInput(id="code", label="Code of the voucher", required=True),
                Button(id="add-voucher", label="Add", style="primary"),
            ]
        )


    @cards.tool("review_form")
    def review(details: dict[str, Any] | str) -> Card | None:
        """
        Ask how a delivery was.

        Args:
            details (dict[str, Any] | str): The order, or why there is none.

        Returns:
            Card | None: The stars, a box for a few words, and the button.
        """
        if not isinstance(details, dict):
            return None
        return Card(
            widgets=[
                Header(text="How was the delivery?", subtitle=details["item"]),
                Rating(id="stars", label="Your stars", required=True),
                TagsInput(id="words", label="What stood out?", placeholder="fast, careful"),
                Button(
                    id="send-review", label="Send", style="primary", value=details["id"]
                ),
            ]
        )


    @cards.tool("my_spending")
    def spending(result: dict[str, Any]) -> Card:
        """
        Show what the customer has spent.

        Args:
            result (dict[str, Any]): The result of `my_spending`.

        Returns:
            Card: The sum, and a bar for each item.
        """
        figures = [
            Metric(label="Spent", value=f"${result['spent']:.2f}"),
            Metric(label="Orders", value=result["orders"]),
        ]
        if result["refunded"]:
            figures.append(Metric(label="Paid back", value=f"${result['refunded']:.2f}"))
        parts: list[Any] = [Header(text="Your orders so far"), Metrics(items=figures)]
        if result["items"]:
            parts.append(
                BarChart.from_records(
                    result["items"], labels="item", series={"spent": "Spent"}, unit="$"
                )
            )
        return Card(widgets=parts)
    ```

??? example "chat.py"

    ```python title="examples/support_desk/chat.py"
    """What the web page and the terminal of the Support Desk have in common."""

    import os
    from collections.abc import Iterator
    from contextlib import contextmanager
    from typing import Any

    import psycopg

    import database
    from ag_ui_kit import (
        AgUiKitError,
        Attachments,
        ChatSession,
        Interaction,
        Labels,
        Usage,
    )
    from ag_ui_kit.client.items import MessageItem
    from cards import cards
    from refund_form import a2ui

    AGENT = os.environ.get("AGENT_URL", "http://127.0.0.1:8000")
    USER = os.environ.get("SUPPORT_DESK_USER", "user")
    # The customer behind each login. A shop reads this from its database
    CUSTOMERS = {USER: os.environ.get("SUPPORT_DESK_CUSTOMER", "ana@example.com")}

    # What both a model and a card can read. A photo of another type is refused
    PHOTOS = ["image/png", "image/jpeg", "image/gif", "image/webp"]


    @contextmanager
    def _for_customers() -> Iterator[None]:
        """Show a sentence in place of the text of an error of the database."""
        try:
            yield
        except psycopg.Error as error:
            print(f"The database failed: {error}")
            text = "Something went wrong on our side. Please try again."
            # The chat shows the text of this error as it is
            raise AgUiKitError(text) from error


    def rated(message: MessageItem, session: ChatSession) -> None:
        """
        Keep a rating and its comment, with the run that wrote the answer.

        Args:
            message (MessageItem): The answer.
            session (ChatSession): The chat.
        """
        with _for_customers():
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
        with _for_customers():
            database.count_tokens(session.user, usage.total_tokens or 0)


    async def add_voucher(interaction: Interaction, session: ChatSession) -> None:
        """
        Add a voucher to the credit of the customer. The model never sees the code.

        Args:
            interaction (Interaction): The click, with the code.
            session (ChatSession): The chat.
        """
        code = interaction.values["code"]
        try:
            with _for_customers():
                dollars = database.redeem(CUSTOMERS[session.user], code)
        except ValueError as error:
            await session.send(f"The shop refused my voucher: {error}")
            return
        await session.send(f"I added a voucher for ${dollars:.2f}.")


    async def send_review(interaction: Interaction, session: ChatSession) -> None:
        """
        Keep the stars and the words for a delivery, then tell the agent.

        Args:
            interaction (Interaction): The click, with the answers.
            session (ChatSession): The chat.
        """
        stars, words = interaction.values["stars"], interaction.values["words"]
        with _for_customers():
            database.review(CUSTOMERS[session.user], interaction.value, stars, words)
        text = f": {', '.join(words)}" if words else ""
        await session.send(f"I gave the delivery {stars} of 5 stars{text}.")


    def suggest(session: ChatSession) -> list[str]:
        """
        Offer the most frequent questions until the customer has written.

        Args:
            session (ChatSession): The chat.

        Returns:
            list[str]: The messages to offer.
        """
        if session.messages:
            return []
        return [
            "Where is my order?",
            "Something is wrong with my order.",
            "How much have I spent?",
        ]


    def options_for(user: str) -> dict[str, Any]:
        """
        Return the options of the chat of one customer.

        Args:
            user (str): The name that the customer has logged in with.

        Returns:
            dict[str, Any]: The options, for `web.chat` and `terminal.run`.
        """
        return {
            "title": "Support",
            "user": user,
            # The agent serves this customer only
            "headers": {"X-Customer": CUSTOMERS[user]},
            "cards": cards,
            "a2ui": a2ui,
            "actions": {"add-voucher": add_voucher, "send-review": send_review},
            "labels": Labels(
                welcome="Hi, how can we help?",
                approve="Yes, please",
                deny="No, thank you",
                approved="You confirmed this",
                tools={
                    "my_orders": "Look up your orders",
                    "refund_form": "Open the form",
                    "refund_order": "Pay you back",
                    "show_products": "Look for other items",
                    "my_spending": "Add up your orders",
                    "add_photos": "Keep your photos",
                    "return_rules": "Read the rules for returns",
                    "voucher_form": "Open the box for the code",
                    "review_form": "Ask about the delivery",
                    "cancel_order": "Cancel the order",
                    "swap_order": "Swap the item",
                    "get_order": "Look up the order",
                },
            ),
            "attachments": Attachments(types=PHOTOS, max_size=1_000_000, max_count=3),
            "on_rating": rated,
            "on_usage": used,
            "suggestions": suggest,
        }
    ```

??? example "web.py"

    ```python title="examples/support_desk/web.py"
    """Opens the page of a customer with the Support Desk in its corner, behind a login.

    Start the agent first, then: python web.py
    """

    import asyncio
    import hmac
    import os
    import secrets
    from typing import Any

    import psycopg
    from fastapi.responses import RedirectResponse
    from nicegui import app, run, ui

    import database
    from ag_ui_kit import web
    from cards import status_of
    from chat import AGENT, CUSTOMERS, USER, options_for

    SHOP = "Main Street Shop"
    PASSWORD = os.environ.get("SUPPORT_DESK_PASSWORD", "password")
    # The gallery of ag-ui-kit has a login for all its applications
    IN_GALLERY = bool(os.environ.get("AG_UI_KIT_GALLERY"))
    # Quasar has a `bg-white` of its own, which would stay white in the dark mode
    _CARD = "rounded-xl border border-slate-200 bg-[white] dark:bg-zinc-900 dark:border-zinc-700"
    _QUIET = "text-slate-500 dark:text-zinc-400"
    _COLOURS = {
        "late": "bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-200",
        "delivered": "bg-green-100 text-green-900 dark:bg-green-900/40 dark:text-green-200",
        "cancelled": "bg-slate-100 text-slate-600 dark:bg-zinc-800 dark:text-zinc-300",
    }
    _WAITING = "bg-slate-200 dark:bg-zinc-700"
    _OPEN = "bg-blue-100 text-blue-900 dark:bg-blue-900/40 dark:text-blue-200"


    def look() -> None:
        """Set the colours of a page, for the light and the dark mode."""
        ui.colors(primary="#2563eb")
        ui.query("body").classes("bg-slate-50 dark:bg-zinc-950")
        ui.query(".nicegui-content").classes("p-0")


    @ui.page("/login")
    def login() -> None:
        """Ask for the name and the password. A shop asks its own login service here."""

        async def enter() -> None:
            given = f"{name.value}\n{password.value}".encode()
            if hmac.compare_digest(given, f"{USER}\n{PASSWORD}".encode()):
                app.storage.user["name"] = name.value
                ui.navigate.to("/")
                return
            button.props("loading")
            await asyncio.sleep(1)  # slows down a program that guesses
            button.props(remove="loading")
            password.props("error error-message='The name or the password is wrong.'")

        look()
        with ui.element("div").classes("absolute top-4 right-4"):
            web.draw_mode_button()
        # On a phone, the card keeps a margin
        place = "absolute-center w-[calc(100%-2rem)] max-w-sm"
        with ui.column().classes(f"{place} p-8 gap-5 {_CARD}"):
            with ui.row().classes("items-center gap-3"):
                web.draw_logo()
                ui.label(SHOP).classes("text-lg font-semibold")
            with ui.column().classes("gap-1"):
                ui.label("Log in").classes("text-2xl font-semibold")
                ui.label("See your orders and talk to us").classes(_QUIET)
            name = ui.input("Name").props("outlined autofocus").classes("w-full")
            password = ui.input("Password", password=True, password_toggle_button=True)
            password.props("outlined hide-bottom-space").classes("w-full")
            password.on("keydown.enter", enter)
            button = ui.button("Log in", on_click=enter).props("no-caps unelevated")
            button.classes("w-full h-12 rounded-lg text-base")


    def who_is_here() -> str | None:
        """Return the name of the login. The gallery has asked for one, so nobody is asked again."""
        return USER if IN_GALLERY else app.storage.user.get("name")


    @ui.page("/")
    def page() -> RedirectResponse | None:
        """Show a customer their orders, and open the support chat from the corner."""
        user = who_is_here()
        if user not in CUSTOMERS:
            return RedirectResponse("/login")

        def leave() -> None:
            app.storage.user.clear()
            ui.navigate.to("/login")

        look()
        with ui.row().classes(
            "w-full items-center gap-3 px-6 py-3 border-b border-slate-200 "
            "bg-[white] dark:bg-zinc-900 dark:border-zinc-700"
        ):
            web.draw_logo()
            ui.label(SHOP).classes("text-base font-semibold")
            ui.space()
            credit = ui.label().classes("text-sm font-medium")
            web.draw_mode_button()
            if not IN_GALLERY:
                button = ui.button("Log out", on_click=leave, color=None)
                button.props("flat dense no-caps")
                button.classes("text-blue-600 dark:text-blue-400")

        # Beside the open chat on a wide screen, and in the middle of a wider one
        with ui.column().classes("w-full max-w-xl min-[1400px]:mx-auto p-6 gap-4"):
            ui.label("Your orders").classes("text-2xl font-semibold")
            problem = ui.label("We cannot look up your orders at the moment.")
            problem.classes(_QUIET).set_visibility(False)
            orders = ui.column().classes("w-full gap-3")
        shown: list[dict[str, Any]] = []

        async def refresh() -> None:
            """Show the orders, and then what the support has changed."""
            nonlocal shown
            if who_is_here() != user:
                # The customer has logged out in another tab
                ui.navigate.to("/login")
                return
            try:
                # In a thread, so that a slow database does not stop the other pages
                dollars = await run.io_bound(database.credit, CUSTOMERS[user])
                now = await run.io_bound(database.orders_of, CUSTOMERS[user])
            except psycopg.Error:
                problem.set_visibility(True)
                return
            problem.set_visibility(False)
            credit.set_text(f"Credit ${dollars:.2f}" if dollars else "")
            if now != shown:
                shown = now
                draw(orders, now)

        ui.timer(1.0, refresh)
        # The open chat leaves the header free on a low screen
        height = "min(640px, calc(100dvh - 96px))"
        ui.query("body").style(f"--agk-panel-height: {height}")
        web.chat(AGENT, layout="popup", **options_for(user))
        return None


    def draw(place: ui.column, orders: list[dict[str, Any]]) -> None:
        """
        Draw one line for each order, with a bar that shows how far it is.

        Args:
            place (ui.column): Where the lines stand.
            orders (list[dict[str, Any]]): The orders, the newest first.
        """
        place.clear()
        for order in orders:
            status = status_of(order)
            done = 1 + bool(order["packed"]) + bool(order["delivered"])
            with place, ui.column().classes(f"w-full p-4 gap-3 {_CARD}"):
                with ui.row().classes("w-full items-center no-wrap gap-2 sm:gap-4"):
                    with ui.column().classes("gap-0 grow"):
                        ui.label(order["item"]).classes("text-base font-medium")
                        text = f"Order {order['id']}, {order['ordered']}"
                        ui.label(text).classes(f"text-sm whitespace-nowrap {_QUIET}")
                    colours = _COLOURS.get(status, _OPEN)
                    ui.label(status.capitalize()).classes(
                        f"px-2 sm:px-3 py-1 rounded-full text-sm font-medium "
                        f"whitespace-nowrap {colours}"
                    )
                    price = ui.label(f"${order['price']:.2f}")
                    price.classes("sm:w-16 text-right font-medium")
                if status not in ("delivered", "cancelled"):
                    with ui.row().classes("w-full gap-1 no-wrap"):
                        for step in range(3):
                            colour = "bg-blue-600" if step < done else _WAITING
                            ui.element("div").classes(f"grow h-1.5 rounded-full {colour}")
                if order["swapped_for"]:
                    ui.label(f"Swapped for: {order['swapped_for']}").classes(
                        f"text-sm {_QUIET}"
                    )
                if order["refunded"]:
                    paid = f"${order['refunded']:.2f} paid back"
                    ui.label(paid).classes(f"text-sm {_QUIET}")


    if __name__ in {"__main__", "__mp_main__"}:
        database.prepare()
        ui.run(
            host="127.0.0.1",
            port=int(os.environ.get("WEB_PORT", "8080")),
            title=SHOP,
            favicon=web.favicon(),
            reload=False,
            show=False,
            # Signs the cookie of a login. Without the variable, a restart ends every login
            storage_secret=os.environ.get("STORAGE_SECRET") or secrets.token_hex(32),
        )
    ```

??? example "app.yaml"

    ```yaml title="examples/support_desk/app.yaml"
    title: Support Desk
    description: The support chat of an online shop, beside the orders of a customer
    icon: icon.svg
    model: ollama:qwen3.5:4b
    agent: agent.py
    web: web.py
    data: load.py
    variables:
      - SUPPORT_DESK_DB
      - SUPPORT_DESK_USER
      - SUPPORT_DESK_CUSTOMER
      - DESFLOW_URL
      - DESFLOW_USER
      - DESFLOW_PASSWORD
    ```

??? example "icon.svg"

    ```xml title="examples/support_desk/icon.svg"
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
      <rect width="64" height="64" rx="14" fill="#2563eb"/>
      <path d="M18 14h28a6 6 0 0 1 6 6v17a6 6 0 0 1-6 6H31L20 53V43h-2a6 6 0 0 1-6-6V20a6 6 0 0 1 6-6z" fill="#fff"/>
      <circle cx="22" cy="28.5" r="3" fill="#2563eb"/>
      <circle cx="32" cy="28.5" r="3" fill="#2563eb"/>
      <circle cx="42" cy="28.5" r="3" fill="#2563eb"/>
    </svg>
    ```

??? example "requirements.txt"

    ```text title="examples/support_desk/requirements.txt"
    ag-ui-kit[web,terminal]>=0.6.0
    # With the clients of the cloud models
    pydantic-ai-slim[ag-ui,openai,anthropic,google]>=2.84.0
    uvicorn>=0.38.0
    psycopg[binary]>=3.2
    # Loads the orders through the desflow server
    httpx>=0.27
    # Starts the desflow server and PostgreSQL
    odctl>=1.16.0,<2
    ```

??? example "terminal.py"

    ```python title="examples/support_desk/terminal.py"
    """Opens the Support Desk in the terminal.

    Start the agent first, then: python terminal.py
    """

    import database
    from ag_ui_kit import terminal
    from chat import AGENT, USER, options_for

    if __name__ == "__main__":
        database.prepare()
        terminal.run(AGENT, **options_for(USER))
    ```
