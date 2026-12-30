"""Use it for one picture. `Gallery` shows several in a row. The address starts with `https://` or `http://`, or the picture stands in the card as a `data:` address. An address of a file on a disk is refused.

Keyboard: It takes no focus. A screen reader reads `alt`.

Terminal: A terminal that can draw pictures, such as Kitty or Ghostty, shows the picture when `Media(picture_hosts=[...])` names its server. Every other terminal shows `alt`, the caption and the address.
"""

# --8<-- [start:example]
from ag_ui_kit import Image

example = Image(
    url="https://jaehyeon.me/ag-ui-kit/latest/assets/widgets/parcel-front.png",
    alt="Parcel with a hole at its right corner",
)
# --8<-- [end:example]

# Caption: A line below the picture.
# --8<-- [start:caption]
with_caption = Image(
    url="https://jaehyeon.me/ag-ui-kit/latest/assets/widgets/parcel-front.png",
    alt="Parcel with a hole at its right corner",
    caption="Parcel of order 1042, as the customer got it",
)
# --8<-- [end:caption]


if __name__ == "__main__":
    from show import show

    show(globals())
