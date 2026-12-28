"""Gives each agent of a chat the token that belongs to it."""

from ag_ui_kit import HttpAgent, web

# --8<-- [start:headers]
agents = {
    "Shop Assistant": HttpAgent(
        "http://127.0.0.1:8000", headers={"Authorization": "Bearer shop-token"}
    ),
    "Operations": HttpAgent(
        "http://127.0.0.1:8001", headers={"Authorization": "Bearer operations-token"}
    ),
}
# --8<-- [end:headers]

if __name__ in {"__main__", "__mp_main__"}:
    web.run(agents)
