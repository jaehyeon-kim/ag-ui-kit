"""Small apps of the standard library, which start fast and need no package."""

import base64
import hashlib
import zipfile
from collections.abc import Callable
from pathlib import Path

MakeApp = Callable[..., Path]

SERVER = """
import json, os, sys, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/end":
            print("the app ends now", flush=True)
            os._exit(3)
        if self.path == "/agent":
            text = urllib.request.urlopen(os.environ["AGENT_URL"]).read().decode()
        elif self.path == "/variables":
            text = json.dumps(dict(os.environ))
        elif self.path == "/headers":
            text = json.dumps(dict(self.headers))
        else:
            text = NAME
        self.send_response(200)
        self.end_headers()
        self.wfile.write(text.encode())

    def log_message(self, *args):
        pass

ThreadingHTTPServer(("127.0.0.1", int(os.environ[PORT])), Handler).serve_forever()
"""
AGENT = 'NAME, PORT = "the agent", "AGENT_PORT"\n' + SERVER
WEB = 'NAME, PORT = "the page", "WEB_PORT"\n' + SERVER


def make_wheel(folder: Path, name: str, version: str) -> None:
    """Write a wheel with one module, whose `VERSION` is that of the wheel."""
    info = f"{name}-{version}.dist-info"
    files = {
        f"{name}.py": f"VERSION = {version!r}\n",
        f"{info}/METADATA": f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n",
        f"{info}/WHEEL": "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
    }
    record = ""
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(folder / f"{name}-{version}-py3-none-any.whl", "w") as wheel:
        for path, text in files.items():
            wheel.writestr(path, text)
            digest = hashlib.sha256(text.encode()).digest()
            mark = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
            record += f"{path},sha256={mark},{len(text.encode())}\n"
        wheel.writestr(f"{info}/RECORD", f"{record}{info}/RECORD,,\n")
