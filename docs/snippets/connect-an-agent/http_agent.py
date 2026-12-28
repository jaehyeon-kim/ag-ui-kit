"""An agent as an object, with an address that answers with its capabilities."""

from ag_ui_kit import HttpAgent, terminal

# --8<-- [start:agent]
agent = HttpAgent(
    "http://127.0.0.1:8000",
    headers={"Authorization": "Bearer shop-token"},
    capabilities_url="http://127.0.0.1:8000/capabilities",
)

if __name__ == "__main__":
    terminal.run(agent)
# --8<-- [end:agent]
