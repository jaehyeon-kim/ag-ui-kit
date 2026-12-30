# Chat Items

Chat items are the entries of a chat. `session.items` holds them from top to bottom, and options such as `message_actions` and `on_rating` take one. They are imported from `ag_ui_kit.client.items`.

## ag_ui_kit.client.items.Item

```python
Item(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
)
```

One entry of a chat.

### card

```python
card = None
```

The card that shows the item, or None when it has none.

### data

```python
data = None
```

The value behind the card, such as the parsed result of a tool.

### id

```python
id
```

Identifies the item in its chat.

### kind

```python
kind
```

What the item is: message, reasoning, tool, subagent, state, activity, approval or notice.

### name

```python
name = ''
```

What a component registry finds the item by, such as the name of the tool.

### run_id

```python
run_id = ''
```

The run that brought it, as the agent and its trace name it. It is empty for what the user wrote, and in conversations from before version 0.5.0.

### subagent

```python
subagent = ''
```

The id of the `SubagentItem` that it belongs to, empty for the agent itself.

## ag_ui_kit.client.items.MessageItem

```python
MessageItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
    role="assistant",
    text="",
    done=True,
    rating=None,
    comment="",
    time=None,
    attachments=(),
    pressed=False,
    usage=None,
)
```

Bases: `Item`

A message of the user or the agent.

### attachments

```python
attachments = ()
```

The files that the user sent with it.

### comment

```python
comment = ''
```

What the user wrote about a rating of `down`.

### done

```python
done = True
```

Whether the text is complete.

### pressed

```python
pressed = False
```

Whether the user pressed a button of an interface in place of writing. `text` is then what the button says, and the message cannot be changed.

### rating

```python
rating = None
```

What the user thinks of the answer.

### role

```python
role = 'assistant'
```

`user` or `assistant`.

### text

```python
text = ''
```

The text so far, with Markdown formatting.

### time

```python
time = None
```

When it began, or None in conversations from before version 0.5.0.

### usage

```python
usage = None
```

The tokens of the runs that led to the answer. The last message of an answer has them.

## ag_ui_kit.client.items.ReasoningItem

```python
ReasoningItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
    text="",
    done=False,
    seconds=0.0,
)
```

Bases: `Item`

What the agent thinks before it answers.

### done

```python
done = False
```

Whether the agent has finished to think.

### seconds

```python
seconds = 0.0
```

How long the agent thought, once it is done.

### text

```python
text = ''
```

The thoughts so far, with Markdown formatting. Some agents keep them to themselves, and the text stays empty.

## ag_ui_kit.client.items.ToolItem

```python
ToolItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
    arguments=dict(),
    status="running",
    text="",
)
```

Bases: `Item`

A tool call of the agent, with its result in `data`.

### arguments

```python
arguments = field(default_factory=dict)
```

The arguments, empty until the agent has sent all of them.

### result

```python
result
```

The parsed result, None before it arrives.

### status

```python
status = 'running'
```

`waiting` is a call that waits for the user's approval.

### text

```python
text = ''
```

The result as text, or why the call failed.

## ag_ui_kit.client.items.SubagentItem

```python
SubagentItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
    description="",
    status="running",
    text="",
)
```

Bases: `Item`

An agent that the agent gave a part of the work to. `name` is what the agent calls it.

The items that name it in `subagent` come after it, but not always next to each other, because two sub-agents can work at once.

### description

```python
description = ''
```

What it does, in the words of the agent.

### status

```python
status = 'running'
```

`waiting` is a sub-agent that waits for an answer of the user.

### text

```python
text = ''
```

Why it failed.

## ag_ui_kit.client.items.StateItem

```python
StateItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
)
```

Bases: `Item`

A part of the shared state. `name` is its JSON pointer and `data` its value.

## ag_ui_kit.client.items.ActivityItem

```python
ActivityItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
    view_state=None,
)
```

Bases: `Item`

Progress the agent reports. `name` is its type and `data` its content.

### view_state

```python
view_state = None
```

What an MCP app keeps for the next time that it is shown. The agent never gets it.

## ag_ui_kit.client.items.ApprovalItem

```python
ApprovalItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
    message="",
    arguments=dict(),
    status="open",
    controls=(lambda: Card(widgets=[]))(),
)
```

Bases: `Item`

A question the agent waits for. `name` is the tool that needs the answer, if any.

### arguments

```python
arguments = field(default_factory=dict)
```

The arguments of the tool call to approve.

### controls

```python
controls = field(default_factory=lambda: Card(widgets=[]))
```

The buttons, or the answer once it is given. `card` ends with the same widgets, so a channel shows `controls` only below a component it draws in place of the card.

### message

```python
message = ''
```

What the agent asks.

### status

```python
status = 'open'
```

`answered` is a form that the user has sent, or a button of the agent's card that neither approves nor denies.

## ag_ui_kit.client.items.NoticeItem

```python
NoticeItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
    level="info",
    text="",
    retry=False,
)
```

Bases: `Item`

A line about the chat itself, such as an agent that cannot be reached.

### retry

```python
retry = False
```

Whether `ChatSession.retry` can start the broken run again.

## ag_ui_kit.client.items.ToolGroup

```python
ToolGroup(*, items)
```

Two or more tool calls in a row, which a channel shows as one line that opens.

### failed

```python
failed
```

How many of the calls failed.

### items

```python
items
```

The calls, from the first to the last.

### running

```python
running
```

The call that goes on now, the latest one when there are several.

## ag_ui_kit.client.items.WaitingMessage

```python
WaitingMessage(*, id, text, attachments=())
```

A message that the user sent during a run. It goes out when the run ends.

### id

```python
id
```

Identifies the message until it is sent.
