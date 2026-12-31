# Map

Places on a map, or as a list where the application names no server for maps. Use it for places whose distance or order matters. A single address is enough as a value of [`Fields`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/fields/index.md). The images of a map come from the server in `map_tiles` of [`Media`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Media), which the chat takes as `media`. Without it, the chat asks no server and shows a list of the places.

```python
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
```

______________________________________________________________________

## Route

With `route`, a line joins the places in their order, and each has its number. A text stands below a name.

```python
way_of_the_van = Map(
    places=[
        Place(label="Warehouse North", latitude=53.55, longitude=9.99),
        Place(label="Oskar Lind", latitude=53.36, longitude=9.21, text="About 11:00"),
        Place(label="Ana Souza", latitude=53.08, longitude=8.8, text="About 14:30"),
    ],
    route=True,
)
```

______________________________________________________________________

## List of Places

Without `map_tiles`, the chat shows the names and the coordinates.

```python
without_a_server = Map(
    places=[
        Place(label="Warehouse North", latitude=53.55, longitude=9.99),
        Place(label="Ana Souza", latitude=53.08, longitude=8.8),
    ]
)
```

______________________________________________________________________

## Fields

| Field    | Type          | Default  | Description                                                             |
| -------- | ------------- | -------- | ----------------------------------------------------------------------- |
| `places` | `list[Place]` | required | The places                                                              |
| `route`  | `bool`        | `False`  | Whether a line joins the places in their order, which are then numbered |

**`Place`:** One place of a `Map`.

| Field       | Type           | Default  | Description                                   |
| ----------- | -------------- | -------- | --------------------------------------------- |
| `label`     | `str`          | required | Name of the place                             |
| `latitude`  | `int or float` | required | Degrees to the north, below zero to the south |
| `longitude` | `int or float` | required | Degrees to the east, below zero to the west   |
| `text`      | `str or None`  | `None`   | A smaller line, such as the address           |

The first example as JSON

```json
{
  "type": "map",
  "places": [
    {
      "label": "Warehouse North",
      "latitude": 53.55,
      "longitude": 9.99
    },
    {
      "label": "Ana Souza",
      "latitude": 53.08,
      "longitude": 8.8
    }
  ]
}
```

______________________________________________________________________

## Keyboard

Tab goes to the map, the arrow keys move it, and + and - change its size.

______________________________________________________________________

## In the Terminal

The places stand in a list with their coordinates, also when the application names a server.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/map_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/map_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/map_widget.py web
uv run --all-extras python docs/snippets/widgets/map_widget.py terminal
```
