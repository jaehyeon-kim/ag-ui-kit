"""Use it for several words that the user makes up, such as the tags of an order. `Select` with `multiple` offers the words.

Keyboard: Enter or a comma ends a word, and so does leaving the box. Backspace in the empty box removes the last word.

Terminal: The words stand on one line with a comma between two of them.
"""

# --8<-- [start:example]
from ag_ui_kit import TagsInput

example = TagsInput(id="tags", label="Tags of the order", value=["fragile", "gift"])
# --8<-- [end:example]

# Placeholder: A grey text shows an example while the box is empty.
# --8<-- [start:placeholder]
with_placeholder = TagsInput(
    id="tags", label="Tags of the order", placeholder="Add a tag"
)
# --8<-- [end:placeholder]


if __name__ == "__main__":
    from show import show

    show(globals())
