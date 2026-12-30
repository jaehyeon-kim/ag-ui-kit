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

Docker has to run, and [Ollama](https://ollama.com/) needs the model:

```bash
ollama pull qwen3.5:4b
```

`LLM_MODEL` names another model or provider. [Use a Language Model](index.md#use-a-language-model) lists the providers and their keys. The model needs tool calls.

---

## Runnable Example

The files are in [`examples/support_desk`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples/support_desk). [odctl](https://jaehyeon.me/odctl/) starts the desflow server and PostgreSQL. `desflow remote` uploads the model of the shop to that server and runs it there:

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
    odctl init
    odctl up desflow-lite

    # 4. Upload the shop to the server, and run it
    desflow remote sim push shop.yaml --name support-desk
    desflow remote run start support-desk --wait

    # 5. Start the agent
    python agent.py
    ```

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
    odctl init
    odctl up desflow-lite

    # 4. Upload the shop to the server, and run it
    desflow remote sim push shop.yaml --name support-desk
    desflow remote run start support-desk --wait

    # 5. Start the agent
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

`odctl down --all` stops the services and removes their containers, with the data in them.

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

To try the steps again with the first orders, run `odctl down --all` and then the steps from 3 of the example.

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

It writes the orders and their steps to PostgreSQL, in the tables `orders` and `steps` of the schema `support_desk`. The Support Desk adds tables for what a customer changes. A new run of the simulation leaves these as they are:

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
    uvicorn.run(app, host="127.0.0.1", port=8000)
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

`for_customers` removes the reasoning of the model from the answer, so a customer sees no line [Thought for a moment](../chat-components.md#reasoning). It also replaces the text of an error, which names the model or its server, by a sentence for customers.

### Language Model

`LLM_MODEL` names a provider and a model. It is `ollama:qwen3.5:4b` when the variable is not set. [Use a Language Model](index.md#use-a-language-model) lists the providers and their keys. The model needs tool calls, and has to read pictures for the photos.

---

## Confirmations

`cancel_order` checks the order first, and raises `ApprovalRequired` only when the shop allows the change. The run ends with an [approval](../guides/approvals.md), and the tool runs again when the customer has confirmed:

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

The form for a damaged or wrong item is an [A2UI card](../guides/agent-interfaces.md), which `refund_card` in [`refund_form.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/examples/support_desk/refund_form.py) describes. The tool returns its messages. `refund_order` takes the choice from the form that the customer has sent, so the model can neither start a refund nor change its amount:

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

The chat runs the [catalog functions](../guides/catalog-functions.md) of the form without the agent. `money_back` writes each choice with its amount, and `is_chosen` checks that a question is answered:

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

---

## Forms for the Shop

The code of a voucher is for the shop and not for a language model. Its form is a card with a [PasswordInput](../widgets/forms/password-input.md), and the button calls a Python function of the chat:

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

The options of the chat are the same for the web and the terminal. They hold these actions, the [labels](../guides/theme-and-layout.md), the limits of [attachments](../guides/attachments.md), and the handlers that write [ratings](../guides/web-channel.md#ratings) and [tokens](../guides/web-channel.md#token-usage) to PostgreSQL:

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

In the other direction, `show_products` returns the names and prices of the items. The card adds their pictures from the folder `photos`, in a [Carousel](../widgets/layout/carousel.md):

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
@ui.page("/")
def page() -> RedirectResponse | None:
    """Show a customer their orders, and open the support chat from the corner."""
    user = app.storage.user.get("name")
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
        if app.storage.user.get("name") != user:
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

Without a login the page leads to `/login`:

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

The name and the password are `user` and `password`. `SUPPORT_DESK_USER` and `SUPPORT_DESK_PASSWORD` change them, and `SUPPORT_DESK_CUSTOMER` takes the email address of another customer. `STORAGE_SECRET` keeps a login over a restart of the page. `SUPPORT_DESK_DB` takes the address of another PostgreSQL, for the agent and the chats.
