"""Use it for places whose distance or order matters. A single address is enough as a value of `Fields`. The images of a map come from the server in `map_tiles` of [`Media`](../../../reference/api/client.md#ag_ui_kit.Media), which the chat takes as `media`. Without it, the chat asks no server and shows a list of the places.

Keyboard: Tab goes to the map, the arrow keys move it, and + and - change its size.

Terminal: The places stand in a list with their coordinates, also when the application names a server.
"""

# --8<-- [start:example]
from ag_ui_kit import Map, Media, Place

example = Map(
    places=[
        Place(label="Warehouse North", latitude=53.55, longitude=9.99),
        Place(label="Ana Souza", latitude=53.08, longitude=8.8),
    ]
)

media = Media(
    map_tiles="https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    map_credit="© OpenStreetMap contributors",
    map_credit_url="https://www.openstreetmap.org/copyright",
)
# --8<-- [end:example]

# Route: With `route`, a line joins the places in their order, and each has its number. A
# text stands below a name.
# --8<-- [start:route]
way_of_the_van = Map(
    places=[
        Place(label="Warehouse North", latitude=53.55, longitude=9.99),
        Place(label="Oskar Lind", latitude=53.36, longitude=9.21, text="About 11:00"),
        Place(label="Ana Souza", latitude=53.08, longitude=8.8, text="About 14:30"),
    ],
    route=True,
)
# --8<-- [end:route]

# List of Places: Without `map_tiles`, the chat shows the names and the coordinates.
# --8<-- [start:list]
without_a_server = Map(
    places=[
        Place(label="Warehouse North", latitude=53.55, longitude=9.99),
        Place(label="Ana Souza", latitude=53.08, longitude=8.8),
    ]
)
# --8<-- [end:list]


if __name__ == "__main__":
    from show import show

    show(globals())
