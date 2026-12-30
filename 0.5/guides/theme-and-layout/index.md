# Theme and Layout

`web.Theme`, `web.Brand` and the option `parts` change the look of the web chat. The theme sets colours, fonts, corners and a stylesheet, the brand sets the logo and the pictures of the speakers, and `parts` draws the title bar, the greeting and the footer. All of them are options of `web.run` and `web.chat`, and need the extra `web`. The terminal takes [a theme of Textual](https://jaehyeon.me/ag-ui-kit/latest/guides/terminal-channel/#theme-and-styles).

______________________________________________________________________

## Set a Theme

This chat has a theme, a brand, other texts and a footer:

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

| Option   | Type                 | What it sets                                                                                                         |
| -------- | -------------------- | -------------------------------------------------------------------------------------------------------------------- |
| `theme`  | `web.Theme`          | [colours, fonts, corners](#set-colours-and-fonts) and a [stylesheet](#add-a-stylesheet)                              |
| `brand`  | `web.Brand`          | [logo, icon of the browser tab and pictures of the speakers](#add-a-logo)                                            |
| `parts`  | mapping of functions | [title bar, greeting and footer](#draw-a-part)                                                                       |
| `labels` | `Labels`             | the [texts of the chat](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#answers-and-texts), in any language |

A theme changes only the chat, and not the page around it.

______________________________________________________________________

## Set Colours and Fonts

`web.Theme` takes these fields, all as keywords:

| Field               | Default    | Type             | What it does                                                                                                                     |
| ------------------- | ---------- | ---------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| `light`             |            | `web.Colors`     | colours of the light mode                                                                                                        |
| `dark`              |            | `web.Colors`     | colours of the dark mode. `primary`, `success`, `warning` and `danger` come from `light` when they are left out                  |
| `mode`              | `"system"` | text             | `"light"`, `"dark"`, or `"system"`. With `"system"`, `web.run` follows the system of the user, and `web.chat` the page around it |
| `font`, `mono_font` | `None`     | text             | fonts of the text and of code, as CSS writes them. The page has to load a font that the system of the user does not have         |
| `radius`            | `None`     | int from 0 to 24 | radius of the corners of a card, in pixels. The other corners follow it                                                          |
| `css`               | `None`     | `Path`, or text  | a [stylesheet](#add-a-stylesheet)                                                                                                |

`web.Colors` takes a colour as `#rrggbb` for each role. A role that is left out keeps its default:

| Role                           | Where it is used                                                                               |
| ------------------------------ | ---------------------------------------------------------------------------------------------- |
| `primary`                      | the main button, links and the ring around the element in focus                                |
| `page`                         | the background of the page of `web.run`. In a page with `web.chat`, the chat has no background |
| `surface`                      | the background of cards and of the message box                                                 |
| `quiet`                        | the background of the user's messages and of code                                              |
| `text`, `muted`                | the text, and secondary text such as tool calls                                                |
| `border`                       | the border of cards and the lines of tables                                                    |
| `control`                      | the border of boxes, lighter around a button and the message box                               |
| `success`, `warning`, `danger` | an approval, something that waits for the user, and an error                                   |

A wrong value raises a `ValueError` that names it. So does a `text` or `muted` colour with a contrast below 4.5 on `page`, `surface` or `quiet`. A link or a state in a colour that would be hard to read is shown in a darker or lighter shade.

With the mode `"system"`, a page of `web.run` has a button for light and dark in its title bar. The browser keeps the choice in the cookie `agk-mode` for a year, and the login page of `ag-ui-kit serve` follows it. With `"light"` or `"dark"` there is no button.

On a page with `web.chat`, `web.draw_mode_button()` draws the button where it is called, such as in the header. It sets the mode of the whole page, so the page calls it once and does not call `ui.dark_mode`.

______________________________________________________________________

## Add a Logo

`web.Brand` takes these fields, all as keywords and all optional:

| Field       | What it is                                                                                                                         |
| ----------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| `logo`      | the picture before the title, and above the greeting of an empty chat. The default is the icon of ag-ui-kit, and `None` shows none |
| `logo_dark` | the logo of the dark mode. It needs `logo`                                                                                         |
| `icon`      | the icon of the browser tab, with the same default                                                                                 |
| `assistant` | what stands beside the answers                                                                                                     |
| `user`      | what stands beside the messages of the user                                                                                        |

A picture is the path of a file, or an address that starts with `https://`, `http://` or `data:image/`. A file ends in `.gif`, `.ico`, `.jpeg`, `.jpg`, `.png`, `.svg` or `.webp`. The server gives out only that file, and not its folder. `icon`, `assistant` and `user` also take an emoji or up to three letters. A file that does not exist, or another type, raises a `ValueError`.

`web.run` sets the icon of the tab. A page with `web.chat` starts with `ui.run` of NiceGUI, and `ui.run(favicon=web.favicon(brand))` sets it there. `web.draw_logo(brand)` draws the logo in another part of the page, such as its header. Without a `Brand`, both show the icon of ag-ui-kit.

______________________________________________________________________

## Add a Stylesheet

`css` of `web.Theme` takes the path of a CSS file, or the styles as text. A path has to be a `Path`, and a file that does not exist raises a `ValueError`. The styles are stronger than those of the chat, without `!important`.

These names stay the same from version to version:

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

______________________________________________________________________

## Draw a Part

`parts` maps a name to a function that draws NiceGUI elements. The function gets the `ChatSession`:

| Name      | Where it is drawn                                    |
| --------- | ---------------------------------------------------- |
| `title`   | in the title bar, in place of the logo and the title |
| `welcome` | in an empty chat, in place of the greeting           |
| `footer`  | below the message box                                |

Any other name raises a `ValueError`. The place of the chat on a page is set by [`layout`](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#as-a-panel) of `web.chat`.

______________________________________________________________________

## Accessibility

The web chat works without a mouse and with a screen reader:

| Part     | How it works                                                                                                                                |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| Keyboard | Tab reaches every control, and a ring marks the one in focus. Escape closes a menu, a panel and a dialog                                    |
| Answers  | a screen reader reads an answer once it is complete, not word by word. It also reads what the agent does, such as a tool call or a question |
| Language | `Labels(language="de")` sets the language of the page, with which a screen reader chooses its voice. The default is `en`                    |
| Contrast | text has a contrast of at least 4.5 in both modes, and [a theme](#set-colours-and-fonts) with less raises an error                          |
| Status   | each status has a different sign, not only a different colour                                                                               |
| Charts   | the numbers of a chart are also in a table that only a screen reader reads                                                                  |
| Motion   | the signs of a running tool, a task and the microphone stand still when the system asks for less motion                                     |

A custom component and a stylesheet have to keep these rules themselves. With `web.chat`, `language` applies to the chat, and the page around it sets its language itself. The chat has no violation of the serious rules of [axe-core](https://github.com/dequelabs/axe-core) in Chrome. It has not been tested with VoiceOver, NVDA or JAWS.

______________________________________________________________________

## Runnable Example

[`docs/snippets/theme-and-layout/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/theme-and-layout/example.py) holds the chat of the picture, with [`shop.css`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/theme-and-layout/shop.css) and [`logo.svg`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/theme-and-layout/logo.svg) in the same folder:

```bash
uv run --all-extras python docs/snippets/theme-and-layout/example.py
```
