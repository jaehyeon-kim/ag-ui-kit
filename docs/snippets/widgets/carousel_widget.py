"""Use it for things that the user compares and chooses from, such as products. `Gallery` shows pictures alone, and `Table` shows many entries with few words. Each small card holds any widget, and a button in it says which one the user chose.

Keyboard: Tab goes to the row, and the arrow keys left and right move it. Tab then goes from button to button.

Terminal: The row moves with the arrow keys too.
"""

# --8<-- [start:example]
from ag_ui_kit import Button, Carousel, Image, Section

FOLDER = "https://jaehyeon.me/ag-ui-kit/latest/assets/widgets"
PRODUCTS = [
    ("Linen shirt", "$52.00", "shirt"),
    ("Rain jacket", "$89.00", "jacket"),
    ("Wool scarf", "$48.00", "scarf"),
    ("Canvas bag", "$31.00", "bag"),
]

example = Carousel(
    slides=[
        [
            Image(url=f"{FOLDER}/{name}.png", alt=title),
            Section(title=title, text=price),
            Button(id=name, label="Choose", value=f"I take the {title.lower()}."),
        ]
        for title, price, name in PRODUCTS
    ]
)
# --8<-- [end:example]


if __name__ == "__main__":
    from show import show

    show(globals())
