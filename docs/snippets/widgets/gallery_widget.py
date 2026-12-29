"""Use it for several pictures of one thing. `Image` shows one of them large. A click on a picture shows it large below the row, and a second click closes it.

Keyboard: Tab goes from picture to picture, and Enter or Space opens one.

Terminal: The pictures stand below each other, as an `Image` does.
"""

# --8<-- [start:example]
from ag_ui_kit import Gallery, Picture

FOLDER = "https://jaehyeon.me/ag-ui-kit/latest/assets/widgets"

example = Gallery(
    images=[
        Picture(url=f"{FOLDER}/parcel-front.png", alt="Parcel with a hole"),
        Picture(url=f"{FOLDER}/parcel-top.png", alt="Top of the parcel"),
        Picture(url=f"{FOLDER}/parcel-label.png", alt="Label of the parcel"),
    ]
)
# --8<-- [end:example]

# Captions: Each picture can have a line below it.
# --8<-- [start:caption]
with_captions = Gallery(
    images=[
        Picture(
            url=f"{FOLDER}/parcel-front.png", alt="Parcel with a hole", caption="Front"
        ),
        Picture(url=f"{FOLDER}/parcel-top.png", alt="Top of the parcel", caption="Top"),
        Picture(
            url=f"{FOLDER}/parcel-label.png", alt="Label of the parcel", caption="Label"
        ),
    ]
)
# --8<-- [end:caption]


if __name__ == "__main__":
    from show import show

    show(globals())
