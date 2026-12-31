"""The extra `gallery` alone has the pages, the proxy, uv, and reads an app."""

from pathlib import Path

from uv import find_uv_bin

from ag_ui_kit.gallery import page, routes
from ag_ui_kit.gallery.spec import read_app

assert Path(find_uv_bin()).is_file()
assert page and routes
assert (
    read_app(Path("docs/snippets/gallery/order-assistant")).title == "Order Assistant"
)
