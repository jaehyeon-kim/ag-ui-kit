# Your Own Style

The web chat takes the colours, the logo and the words of your application. This guide gives the chat of [Web Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/index.md) those of the shop. The terminal has [options of its own](https://jaehyeon.me/ag-ui-kit/latest/guides/terminal-channel/#your-own-style).

## Change the Look

A theme, a brand and a function for the footer are options of `web.run` and `web.chat`:

```python
theme = web.Theme(
    light=web.Colors(primary="#0f766e", page="#faf8f3", quiet="#efebe1"),
    font="Georgia, serif",
    radius=6,
    css=HERE / "shop.css",
)
brand = web.Brand(logo=HERE / "logo.svg", icon=HERE / "logo.svg", assistant="SA")
labels = Labels(welcome="What can we do for you?", hint="Ask about an order.")


def footer(session):
    """Say below the message box who answers."""
    ui.label("An assistant answers, and it can be wrong.")


if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Main Street Shop",
        theme=theme,
        brand=brand,
        labels=labels,
        parts={"footer": footer},
        suggestions=["Cancel order 1042."],
    )
```

## Set Colours and Fonts

`web.Theme` sets the look:

- **`light` and `dark`** hold a `web.Colors` each, with the colours by their role. `dark` takes over the primary, success, warning and danger colours of `light`.
- **`mode`** is `"light"`, `"dark"` or `"system"`, which follows the user's system.
- **`font` and `mono_font`** are written as in CSS. The page has to load a font that the user's system does not have.
- **`radius`** is the radius of a card's corners in pixels, and the other corners follow it.
- **`css`** is the path of a stylesheet, or its text.

| Role                           | Where it is used                                                                                    |
| ------------------------------ | --------------------------------------------------------------------------------------------------- |
| `primary`                      | the main button, links and the ring around the element with the focus                               |
| `page`                         | the ground of the page of `web.run`                                                                 |
| `surface`                      | the ground of cards and of the message box                                                          |
| `quiet`                        | the ground of the user's messages and of code                                                       |
| `text`, `muted`                | the text, and secondary text such as tool calls                                                     |
| `border`, `control`            | the lines of cards and tables, and the border of boxes, lighter around a button and the message box |
| `success`, `warning`, `danger` | an approval, something that waits for the user, and an error                                        |

A link in a colour that would be hard to read is shown in a darker or lighter shade. `web.Theme` refuses a `text` or `muted` colour with too little contrast, and says which one.

## Add a Logo

`web.Brand` takes the logo as `logo`, with `logo_dark` for dark mode. `icon` is the icon of the browser tab, and `assistant` and `user` stand beside the messages. Each of the three is a picture, an emoji or up to three letters. A picture is the path of a file or an address. Only that file is served, never its folder.

## Add a Stylesheet

The option `css` of `web.Theme` adds styles of your own. They are stronger than those of the chat, without `!important`. These names stay the same from version to version:

| Name                                      | What it is                                                                                   |
| ----------------------------------------- | -------------------------------------------------------------------------------------------- |
| `.agk-chat`                               | the whole chat                                                                               |
| `.agk-title`, `.agk-welcome`              | the title bar, and the greeting of an empty chat                                             |
| `.agk-bubble`, `.agk-markdown`            | a message of the user, and an answer                                                         |
| `.agk-call`, `.agk-card`, `.agk-table`    | a tool call, a card, and a table in it                                                       |
| `.agk-button`, `.agk-suggestion`          | a button, and a suggestion                                                                   |
| `.agk-composer`                           | the message box with its button                                                              |
| `.agk-waiting`                            | the messages that wait above the message box                                                 |
| `.agk-history`                            | the list of conversations                                                                    |
| `.agk-panel`                              | the [panel](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#as-a-panel) of `layout` |
| `--agk-primary`                           | a colour, with the name of any role in place of `primary`                                    |
| `--agk-panel-width`, `--agk-panel-height` | the size of the panel                                                                        |

## Draw a Part

A function in `parts` draws a part with NiceGUI. It gets the session. `title` takes the place of the logo and the title, `welcome` that of the greeting, and `footer` stands below the message box. The words of the chat are not parts: [`labels`](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#answers-and-texts) takes them, in any language.

## Runnable Example

[`docs/snippets/your-own-style/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/your-own-style/example.py) holds the chat with the style of the shop. Its stylesheet is [`docs/snippets/your-own-style/shop.css`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/your-own-style/shop.css), and its logo [`docs/snippets/your-own-style/logo.svg`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/your-own-style/logo.svg). Run it to see the chat above:

```bash
uv run --all-extras python docs/snippets/your-own-style/example.py
```
