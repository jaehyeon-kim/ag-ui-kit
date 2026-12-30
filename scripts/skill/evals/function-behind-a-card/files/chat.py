"""The chat of a shop."""

from ag_ui_kit import A2UI, web

if __name__ in {"__main__", "__mp_main__"}:
    web.run("http://127.0.0.1:8000/", title="Shop", a2ui=A2UI(tool=True))
