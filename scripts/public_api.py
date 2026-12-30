"""Write the public API snapshot that tests/unit/test_public_api.py compares with.

The public API is every name in the `__all__` of a package of `PACKAGES`. The snapshot holds
its signature, the public members that a class of ag-ui-kit defines, and the fields of a
Pydantic model. The commands follow, with each argument and option.

The snapshot is the same on every Python the CI matrix runs, because annotations are written
by this file and not by `repr`, which changes between versions.

Usage: uv run --all-extras python scripts/public_api.py
"""

import importlib
import inspect
import sys
import types
import typing
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "tests" / "unit" / "public_api.txt"
HEADER = "# Written by scripts/public_api.py. Do not edit by hand."

# An object is described at the first of these packages that exports it
PACKAGES = (
    "ag_ui_kit",
    "ag_ui_kit.client",
    "ag_ui_kit.client.items",
    "ag_ui_kit.client.scripted",
    "ag_ui_kit.channels",
    "ag_ui_kit.web",
    "ag_ui_kit.terminal",
)


def _annotation(value: Any) -> str:
    """Write a type as the source does."""
    if isinstance(value, str):
        return value
    if value is None or value is type(None):
        return "None"
    if isinstance(value, typing.ForwardRef):
        return value.__forward_arg__
    if isinstance(value, list):
        return f"[{', '.join(map(_annotation, value))}]"
    origin, arguments = typing.get_origin(value), typing.get_args(value)
    if origin is typing.Annotated:
        return _annotation(arguments[0])
    if origin is typing.Union or origin is types.UnionType:
        return " | ".join(map(_annotation, arguments))
    if origin is typing.Literal:
        return f"Literal[{', '.join(map(repr, arguments))}]"
    if origin is not None:
        return f"{_annotation(origin)}[{', '.join(map(_annotation, arguments))}]"
    return str(getattr(value, "__name__", value))


def _signature(function: Any, method: bool = False) -> str:
    """Write the parameters and the return type of a function."""
    signature = inspect.signature(function)
    parts: list[str] = []
    keyword_only = False
    for parameter in list(signature.parameters.values())[int(method) :]:
        text = parameter.name
        if parameter.kind is parameter.VAR_POSITIONAL:
            text, keyword_only = f"*{text}", True
        elif parameter.kind is parameter.VAR_KEYWORD:
            text = f"**{text}"
        elif parameter.kind is parameter.KEYWORD_ONLY and not keyword_only:
            parts.append("*")
            keyword_only = True
        if parameter.annotation is not parameter.empty:
            text += f": {_annotation(parameter.annotation)}"
        if parameter.default is not parameter.empty:
            text += f" = {parameter.default!r}"
        parts.append(text)
    returns = signature.return_annotation
    end = "" if returns is signature.empty else f" -> {_annotation(returns)}"
    return f"({', '.join(parts)}){end}"


def _model_lines(path: str, model: type[BaseModel]) -> Iterator[str]:
    """Describe the fields of a Pydantic model."""
    for name, field in model.model_fields.items():
        default = "" if field.is_required() else f" = {field.get_default()!r}"
        yield f"{path}.{name}: {_annotation(field.annotation)}{default}"


def _member_lines(path: str, cls: type) -> Iterator[str]:
    """Describe the public members of a class, without those of a toolkit."""
    seen: set[str] = set()
    for base in cls.__mro__:
        if not base.__module__.startswith("ag_ui_kit"):
            continue
        fields = getattr(base, "model_fields", {})
        for name, value in vars(base).items():
            if name.startswith("_") or name in seen or name in fields:
                continue
            seen.add(name)
            if isinstance(value, staticmethod | classmethod):
                is_class = isinstance(value, classmethod)
                yield f"{path}.{name}{_signature(value.__func__, is_class)}"
            elif inspect.isfunction(value):
                yield f"{path}.{name}{_signature(value, True)}"
            elif isinstance(value, property):
                yield f"{path}.{name}: property"


def _object_lines() -> Iterator[str]:
    """Describe every exported object once."""
    described: dict[int, str] = {}
    for package in PACKAGES:
        module = importlib.import_module(package)
        for name in sorted(module.__all__):
            value, path = getattr(module, name), f"{package}.{name}"
            if id(value) in described:
                yield f"{path} = {described[id(value)]}"
                continue
            described[id(value)] = path
            if not inspect.isclass(value):
                yield f"{path}{_signature(value)}"
                continue
            if issubclass(value, BaseModel):
                yield f"{path}: model"
                yield from _model_lines(path, value)
            else:
                own = "__init__" in vars(value)
                yield f"{path}{_signature(value.__init__, True) if own else ': class'}"
            yield from _member_lines(path, value)


def _command_lines() -> Iterator[str]:
    """Describe every command with its arguments and options."""
    from typer.main import get_command

    from ag_ui_kit.cli import app

    root: Any = get_command(app)
    found = [("", root)]
    for name, command in root.commands.items():
        found.append((name, command))
        for part, below in getattr(command, "commands", {}).items():
            found.append((f"{name} {part}", below))
    for name, command in found:
        path = f"ag-ui-kit {name}".strip()
        yield path
        for parameter in command.params:
            is_argument = parameter.param_type_name == "argument"
            label = parameter.name if is_argument else "/".join(parameter.opts)
            needed = "required" if parameter.required else "optional"
            yield f"{path} {label}: {parameter.param_type_name}, {needed}"


def snapshot() -> str:
    """Describe the whole public API.

    Returns:
        str: The text of the snapshot file.
    """
    return "\n".join([HEADER, *_object_lines(), *_command_lines()]) + "\n"


def main() -> None:
    """Write the snapshot file."""
    SNAPSHOT.write_text(snapshot(), encoding="utf-8")
    print(f"Wrote {SNAPSHOT.relative_to(ROOT)}", file=sys.stderr)


if __name__ == "__main__":
    main()
