"""A chat that asks for a new token when the old one has run out.

Start the agent with `example.py agent` first, then run this file with `web` or `terminal`.
"""

import sys
import time

TOKENS = {}


async def fetch_token(user):
    """Stand-in for the request to a login service: a token that is valid for ten minutes."""
    return {"text": "shop-token", "ends": time.time() + 600}


# --8<-- [start:headers]
async def headers(session):
    """Return the headers of the next request, with a token of the session's user."""
    token = TOKENS.get(session.user)
    if token is None or token["ends"] < time.time() + 30:
        token = TOKENS[session.user] = await fetch_token(session.user)
    return {"Authorization": f"Bearer {token['text']}"}


options = {"title": "Shop Assistant", "headers": headers}
# --8<-- [end:headers]

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run("http://127.0.0.1:8000", **options)
    else:
        from ag_ui_kit import terminal

        terminal.run("http://127.0.0.1:8000", **options)
