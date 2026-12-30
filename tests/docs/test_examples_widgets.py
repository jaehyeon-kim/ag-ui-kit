"""The three examples together use every widget, as the page Examples says."""

import ast

from docs_helpers import REPO

from ag_ui_kit.models import list_widgets


def _used(source: str) -> set[str]:
    """The classes that the code calls, and the components of A2UI that it names."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call):
            # `Table(...)`, `Table.from_records(...)` and `kit.Table(...)`
            found |= {n.id for n in ast.walk(node.func) if isinstance(n, ast.Name)}
            found |= {
                n.attr for n in ast.walk(node.func) if isinstance(n, ast.Attribute)
            }
        elif isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values, strict=True):
                if (
                    isinstance(key, ast.Constant)
                    and key.value == "component"
                    and isinstance(value, ast.Constant)
                ):
                    found.add(str(value.value))
    return found


def test_the_examples_use_every_widget():
    used: set[str] = set()
    for path in (REPO / "examples").glob("*/*.py"):
        used |= _used(path.read_text())
    missing = [w.class_name for w in list_widgets() if w.class_name not in used]
    assert missing == [], f"no example shows {', '.join(missing)}"
