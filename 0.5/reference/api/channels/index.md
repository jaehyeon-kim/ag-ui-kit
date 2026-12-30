# Channel Classes

`Channel` is the interface that draws a `ChatSession`. The web and the terminal implement it. The classes are imported from `ag_ui_kit`, unless an entry shows another module.

## ag_ui_kit.Channel

Bases: `ABC`

Shows the items of a chat in one place, such as a browser page or a terminal.

The delivery engine awaits the methods one at a time, in the order of the changes.

### decode_interaction

```python
decode_interaction(payload)
```

Read what the user did from an event of the channel's toolkit.

A button sends its value with the answers of every list and box of its card. A select in a card without a button sends its choice at once.

Parameters:

| Name      | Type  | Description | Default    |
| --------- | ----- | ----------- | ---------- |
| `payload` | `Any` | The event.  | *required* |

Returns:

| Type          | Description                                |
| ------------- | ------------------------------------------ |
| `Interaction` | The interaction, for ChatSession.interact. |

### delete

```python
delete(ref)
```

Remove an item.

Parameters:

| Name  | Type  | Description                | Default    |
| ----- | ----- | -------------------------- | ---------- |
| `ref` | `Any` | What post returned for it. | *required* |

### post

```python
post(item)
```

Show a new item at the end.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `item` | `Item` | The item.   | *required* |

Returns:

| Type  | Description                                           |
| ----- | ----------------------------------------------------- |
| `Any` | What update, stream and delete need to find it again. |

### render

```python
render(card)
```

Draw a card.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `card` | `Card` | The card.   | *required* |

Returns:

| Type  | Description                          |
| ----- | ------------------------------------ |
| `Any` | The card in the form of the channel. |

### set_status

```python
set_status(status, suggestions)
```

Show whether the chat takes a message. A channel without a place for it does nothing.

Parameters:

| Name          | Type        | Description                | Default    |
| ------------- | ----------- | -------------------------- | ---------- |
| `status`      | `Status`    | The status of the session. | *required* |
| `suggestions` | `list[str]` | The messages to offer.     | *required* |

### start

```python
start()
```

Get ready to show items.

### stop

```python
stop()
```

Release what `start` took.

### stream

```python
stream(ref, item, delta)
```

Add a piece of text to a message or to reasoning.

Parameters:

| Name    | Type          | Description                | Default                                                           |
| ------- | ------------- | -------------------------- | ----------------------------------------------------------------- |
| `ref`   | `Any`         | What post returned for it. | *required*                                                        |
| `item`  | \`MessageItem | ReasoningItem\`            | The message or the reasoning, whose text holds the piece already. |
| `delta` | `str`         | The piece.                 | *required*                                                        |

### update

```python
update(ref, item)
```

Show an item that changed.

Parameters:

| Name   | Type   | Description                | Default    |
| ------ | ------ | -------------------------- | ---------- |
| `ref`  | `Any`  | What post returned for it. | *required* |
| `item` | `Item` | The item as it is now.     | *required* |

## ag_ui_kit.ChannelCapabilities

```python
ChannelCapabilities(*, streams=True, edits=True)
```

What a channel can do.

The delivery engine leaves out the pieces of a text without `streams`, and the changes of an item without `edits`.

### edits

```python
edits = True
```

Whether an item can change after it was posted.

### streams

```python
streams = True
```

Whether text can be added to a message piece by piece.

## ag_ui_kit.Interaction

```python
Interaction(
    *, item_id, widget_id, value=None, values=dict()
)
```

What the user did with a widget of a card.

### item_id

```python
item_id
```

The item whose card holds the widget.

### value

```python
value = None
```

The value of the button, or what was picked or typed.

### values

```python
values = field(default_factory=dict)
```

The answer of every list and box of the same card, by id. A number is a number, and an empty number, date or time is None.

### widget_id

```python
widget_id
```

The button, select or input.

## ag_ui_kit.channels.Delivery

```python
Delivery(session, channel)
```

Shows one session on one channel.

Connect the two. Nothing is shown before `start`.

Parameters:

| Name      | Type          | Description       | Default    |
| --------- | ------------- | ----------------- | ---------- |
| `session` | `ChatSession` | The conversation. | *required* |
| `channel` | `Channel`     | Where to show it. | *required* |

### item_added

```python
item_added(item)
```

Post a new item, or wait until it is complete on a channel without edits.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `item` | `Item` | The item.   | *required* |

### item_changed

```python
item_changed(item)
```

Update an item, or post it now that it is complete.

Parameters:

| Name   | Type   | Description            | Default    |
| ------ | ------ | ---------------------- | ---------- |
| `item` | `Item` | The item as it is now. | *required* |

### item_removed

```python
item_removed(item)
```

Remove an item that was posted.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `item` | `Item` | The item.   | *required* |

### start

```python
start()
```

Start the channel, show what the session holds and follow its changes.

### status_changed

```python
status_changed(status, suggestions)
```

Pass the status and the suggestions on.

Parameters:

| Name          | Type        | Description                | Default    |
| ------------- | ----------- | -------------------------- | ---------- |
| `status`      | `Status`    | The status of the session. | *required* |
| `suggestions` | `list[str]` | The messages to offer.     | *required* |

### stop

```python
stop()
```

Stop following the session, and stop the channel.

### text_added

```python
text_added(item, delta)
```

Pass a piece of text on. Without streaming, the text goes out when it is complete.

Parameters:

| Name    | Type          | Description     | Default                       |
| ------- | ------------- | --------------- | ----------------------------- |
| `item`  | \`MessageItem | ReasoningItem\` | The message or the reasoning. |
| `delta` | `str`         | The piece.      | *required*                    |
