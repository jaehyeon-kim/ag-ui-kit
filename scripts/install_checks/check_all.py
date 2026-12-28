"""The extra `all` passes the check of each extra that it names in pyproject.toml."""

import runpy
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
extras = tomllib.loads((HERE.parents[1] / "pyproject.toml").read_text())["project"][
    "optional-dependencies"
]
# `all` is the one requirement `ag-ui-kit[web,terminal,...]`
named = extras["all"][0].removeprefix("ag-ui-kit[").removesuffix("]").split(",")
assert sorted(named) == sorted(set(extras) - {"all"})
for name in named:
    runpy.run_path(str(HERE / f"check_{name}.py"), run_name="__main__")
