"""Use it for a file, a command or a change of a file. A short name of code inside a sentence belongs into `Markdown`. The code is shown and never run.

Keyboard: Tab goes to the button that copies the code, then to the code, which the arrow keys scroll.

Terminal: The lines of a `diff` differ by their signs and have no colours. A long line wraps. There is no button that copies the code.
"""

# --8<-- [start:example]
from ag_ui_kit import Code

example = Code(
    text="""def wait(queue, arrivals):
    # The mean wait of an order, in minutes
    return queue / arrivals""",
    language="python",
)
# --8<-- [end:example]

# Changes of a File: With the language `diff`, a line that starts with + is new, and one
# that starts with - is gone.
# --8<-- [start:language]
diff = Code(
    text=""" packers:
-  count: 2
+  count: 3""",
    language="diff",
)
# --8<-- [end:language]

# Title: A line above the code, such as the name of the file.
# --8<-- [start:title]
with_title = Code(
    title="shop.yaml",
    text="packers:\n  count: 3\n  shift: early",
    language="yaml",
)
# --8<-- [end:title]


if __name__ == "__main__":
    from show import show

    show(globals())
