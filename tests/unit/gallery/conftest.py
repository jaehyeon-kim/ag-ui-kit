"""The folder of an app, and the variables of a gallery."""

import os
from pathlib import Path

import pytest
from gallery_apps import AGENT, WEB, MakeApp


@pytest.fixture
def make_app(tmp_path: Path) -> MakeApp:
    """Return a function that writes the folder of an app."""

    def make(
        title: str = "My App",
        *,
        more: str = "",
        folder: Path | None = None,
        **files: str,
    ) -> Path:
        place = folder or tmp_path / "source" / title
        place.mkdir(parents=True)
        contents = {
            "app.yaml": f"title: {title}\n{more}",
            "agent.py": AGENT,
            "web.py": WEB,
            "requirements.txt": "",
        }
        contents |= {name.replace("_py", ".py"): text for name, text in files.items()}
        for name, text in contents.items():
            (place / name).write_text(text, encoding="utf-8")
        return place

    return make


@pytest.fixture
def variables() -> dict[str, str]:
    """Return the variables of this computer that hold no secret, and two that do."""
    names = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME", "USERPROFILE", "LOCALAPPDATA")
    plain = {name: os.environ[name] for name in names if name in os.environ}
    return plain | {
        "ANTHROPIC_API_KEY": "key-of-anthropic",
        "AG_UI_KIT_PASSWORD": "password-of-the-gallery",
        "SHOP_DB": "postgresql://shop:very-secret@db/shop",
    }
