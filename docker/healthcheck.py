"""Tells Docker whether the program of the container answers: the chat or the example agent."""

import os
import sys
import urllib.request

# A proxy of the container's settings cannot reach the container itself
browser = urllib.request.build_opener(urllib.request.ProxyHandler({}))
for port in (os.environ.get("AG_UI_KIT_PORT") or "8080", "8000"):
    try:
        with browser.open(f"http://127.0.0.1:{port}/health", timeout=2):
            sys.exit(0)
    except OSError:
        continue
sys.exit("neither the chat nor the example agent answers")
