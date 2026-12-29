"""Use it for pages that belong to an answer. A link inside a sentence belongs into `Markdown`. Each link opens in a new tab, and the page learns nothing of the chat.

Keyboard: Tab goes from link to link, and Enter opens one.

Terminal: Each address stands below its title, and Enter opens it in the browser.
"""

# --8<-- [start:example]
from ag_ui_kit import Link, Links

example = Links(
    items=[
        Link(title="Track order 1042", url="https://example.com/track/1042"),
        Link(title="Write to the carrier", url="https://example.com/contact"),
    ]
)
# --8<-- [end:example]

# Numbers: With `numbered`, each link has the number that the answer names, as `[1]` does.
# --8<-- [start:numbered]
sources = Links(
    items=[
        Link(title="Returns of damaged parcels", url="https://example.com/returns"),
        Link(title="Prices of the carrier", url="https://example.com/prices"),
    ],
    numbered=True,
)
# --8<-- [end:numbered]

# Source and Text: `source` says who wrote the page, and `text` can hold a quotation.
# --8<-- [start:source]
with_source = Links(
    items=[
        Link(
            title="Returns of damaged parcels",
            url="https://example.com/returns",
            source="Shop handbook",
            text="A damaged parcel can be returned within 30 days.",
        )
    ]
)
# --8<-- [end:source]


if __name__ == "__main__":
    from show import show

    show(globals())
