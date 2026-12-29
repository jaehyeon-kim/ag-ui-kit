"""Measure how well a model fills in the widget catalog, in two forms.

The form `separate` is the catalog as it is, with seven charts. The form `single` has one
`Chart` in their place, whose `kind` names the chart. Both get the 40 requests of
`requests.json`. An answer is checked by the code that draws a card for an agent, so a mistake
counts here when it would reach the user.

    python scripts/skill/catalog/measure.py show single
    python scripts/skill/catalog/measure.py ask <folder>
    python scripts/skill/catalog/measure.py score <folder>

`show` prints the instructions of a form. `ask` starts paid model sessions, 240 for three runs.
It writes each answer into a file of the folder and leaves out what is there, so it can go on
after a stop. `score` reads the files and costs nothing.
"""

import argparse
import json
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from ag_ui_kit import A2UI, Catalog, Labels
from ag_ui_kit.client.a2ui import CATALOG_TOOL_DESCRIPTION, Interfaces, new_surface
from ag_ui_kit.client.a2ui_values import InterfaceError
from ag_ui_kit.models import walk
from ag_ui_kit.models.base import Group

REQUESTS: list[dict[str, Any]] = json.loads(
    Path(__file__).with_name("requests.json").read_text(encoding="utf-8")
)
FORMS = ("separate", "single")
KINDS = {
    "bar": "BarChart",
    "line": "LineChart",
    "pie": "PieChart",
    "scatter": "ScatterChart",
    "radar": "RadarChart",
    "gauge": "GaugeChart",
    "heatmap": "HeatmapChart",
}
# The fields of all seven, and for which kinds each is
SINGLE = """\
- Chart(kind: bar|line|pie|scatter|radar|gauge|heatmap, title?: text, unit?: text, text?: text, \
labels?: [text], series?: [{name: text, values: [number|null]}], values?: [number|null], \
points?: [{name: text, points: [{x: number, y: number}]}], columns?: [text], rows?: [text], \
cells?: [[number|null]], value?: number|null, min?: number, max?: number, label?: text, \
limits?: [{value: number, style: normal|muted|info|success|warning|danger}], x_label?: text, \
y_label?: text, stacked?: true|false, horizontal?: true|false, area?: true|false, \
ring?: true|false). Numbers as a picture. bar compares a few things, line shows how they \
change, and both take labels and series, and stacked. bar takes horizontal, and line takes \
area. pie shows the parts of a whole and takes labels, values and ring. scatter shows whether \
one number depends on another and takes points, x_label and y_label. radar compares a few \
things by several numbers and takes labels, series and max. gauge shows one number between two \
ends and takes value, min, max, label and limits. heatmap is a grid that is darker for a higher \
number and takes columns, rows and cells."""
_ANSWER = """

You have no tool here. Answer with the arguments of the tool and nothing else, as one JSON
object: {"components": [...], "data": {...}}. `data` can be left out."""


def instructions(form: str) -> str:
    """Write what the model reads before the request.

    Args:
        form (str): `separate` or `single`.

    Returns:
        str: The description of the tool, with the catalog in this form.
    """
    lines = Catalog().as_text().split("\n")
    if form == "single":
        charts = [n for n, line in enumerate(lines) if _name(line) in KINDS.values()]
        lines = [
            SINGLE if n == charts[0] else line
            for n, line in enumerate(lines)
            if n not in charts[1:]
        ]
    return CATALOG_TOOL_DESCRIPTION + "\n".join(lines) + _ANSWER


def _name(line: str) -> str:
    return line.removeprefix("- ").partition("(")[0]


def as_separate(component: dict[str, Any]) -> dict[str, Any]:
    """Write a `Chart` as the widget that its kind names.

    Args:
        component (dict[str, Any]): A component of the form `single`.

    Returns:
        dict[str, Any]: The component of the catalog. A field that does not belong to the
            kind stays, so the check of the catalog refuses it.
    """
    if component.get("component") != "Chart":
        return component
    fields = {key: value for key, value in component.items() if key != "kind"}
    kind = component.get("kind")
    names = {"scatter": {"points": "series"}, "heatmap": {"cells": "values"}}
    renamed = names.get(kind, {}) if isinstance(kind, str) else {}
    fields = {renamed.get(key, key): value for key, value in fields.items()}
    # A kind that does not exist stays a Chart, which the catalog does not know
    return fields | {"component": KINDS.get(str(kind), "Chart")}


def check(request: dict[str, Any], form: str, answer: str) -> dict[str, Any]:
    """Judge one answer.

    Args:
        request (dict[str, Any]): The request, with what a right answer holds.
        form (str): The form that the model saw.
        answer (str): What it wrote.

    Returns:
        dict[str, Any]: `drawn`, whether the chat draws it, `chart`, whether it has the
            fitting chart with its settings, `numbers`, whether no number is missing and
            none is made up for a gap, and `problem`, why it is not drawn.
    """
    result: dict[str, Any] = dict.fromkeys(("drawn", "chart", "numbers"), False)
    try:
        written = json.loads(_without_fence(answer))
        components = written["components"]
        if form == "single":
            if any(c.get("component") in KINDS.values() for c in components):
                raise ValueError("a chart that is not in this form")
            components = [as_separate(component) for component in components]
        catalog = Catalog()
        shown = Interfaces(A2UI(catalog=catalog), Labels())
        shown.apply(new_surface("s", components, written.get("data") or {}, catalog))
        card = shown.draw()
        if card is None:
            raise ValueError("the card is empty")
    except (InterfaceError, ValueError, KeyError, TypeError, AttributeError) as error:
        return result | {"problem": f"{type(error).__name__}: {error}"}
    widgets = [place.widget for place in walk(card.widgets)]
    charts = [w for w in widgets if type(w).__name__ == request["chart"]]
    result["drawn"] = True
    result["chart"] = any(
        all(_setting(w, key) == value for key, value in request["settings"].items())
        for w in charts
    )
    found = Counter(
        _numbers([w.model_dump() for w in widgets if not isinstance(w, Group)])
    )
    gaps = request["numbers"].count(None)
    result["numbers"] = not Counter(_numbers(request["numbers"])) - found and (
        not gaps or any(_gaps(w) == gaps for w in charts)
    )
    return result | {"problem": ""}


def _setting(chart: Any, name: str) -> Any:
    """Return a setting of a chart. The limits of a gauge are a style by its value."""
    value = getattr(chart, name)
    if name == "limits":
        return {f"{limit.value:g}": limit.style for limit in value}
    return value


def _gaps(chart: Any) -> int:
    """Count the values that a chart shows as missing."""
    if hasattr(chart, "series"):
        return sum(one.values.count(None) for one in chart.series)
    # A heatmap has a list for each of its rows
    rows = [row if isinstance(row, list) else [row] for row in chart.values]
    return sum(row.count(None) for row in rows)


def _without_fence(answer: str) -> str:
    """Take the JSON out of a code block, which models like to write around it."""
    text = answer.strip()
    if text.startswith("```"):
        text = text.partition("\n")[2].rpartition("```")[0]
    return text


def _numbers(value: Any) -> list[float]:
    """List the numbers in a value. Those of a text count too, as in the figure `12 %`."""
    if isinstance(value, dict):
        return [n for part in value.values() for n in _numbers(part)]
    if isinstance(value, list | tuple):
        return [n for part in value for n in _numbers(part)]
    if isinstance(value, bool) or value is None:
        return []
    try:
        return [float(str(value).replace(",", "").strip(" %"))]
    except ValueError:
        return []


def ask(folder: Path, model: str, runs: int, jobs: int) -> None:
    """Send every request in both forms, and keep the answers.

    Args:
        folder (Path): Where the answers go.
        model (str): The model, as `claude --model` names it.
        runs (int): How often each request is sent.
        jobs (int): How many are sent at once.
    """
    folder.mkdir(parents=True, exist_ok=True)
    # Without tools, settings and files, so that only the instructions count
    command = ["claude", "--print", "--safe-mode", "--strict-mcp-config", "--tools", ""]
    command += ["--no-session-persistence", "--output-format", "text", "--model", model]

    def one(form: str, request: dict[str, Any], run: int) -> str:
        file = folder / f"{request['name']}.{form}.{run}.txt"
        if file.exists():
            return ""
        done = subprocess.run(
            [*command, "--system-prompt", instructions(form)],
            input=request["request"],
            capture_output=True,
            text=True,
            timeout=300,
            cwd=folder,
            check=False,
        )
        if done.returncode:
            return f"{file.name}: {(done.stderr or done.stdout).strip()[-300:]}"
        file.write_text(done.stdout, encoding="utf-8")
        return ""

    with ThreadPoolExecutor(jobs) as pool:
        sent = [
            pool.submit(one, form, request, run)
            for run in range(1, runs + 1)
            for request in REQUESTS
            for form in FORMS
        ]
        failed = [text for text in (task.result() for task in sent) if text]
    if failed:
        sys.exit("\n".join([*failed, f"{len(failed)} have no answer. Run it again."]))


def score(folder: Path) -> str:
    """Judge the answers in a folder.

    Args:
        folder (Path): Where `ask` wrote them.

    Returns:
        str: A table with a line for each form, and each answer that is not right.
    """
    lines = ["| Form | Answers | Drawn | Right chart | All numbers | All three |"]
    lines.append("|---|---|---|---|---|---|")
    wrong = []
    for form in FORMS:
        results = []
        for request in REQUESTS:
            for file in sorted(folder.glob(f"{request['name']}.{form}.*.txt")):
                found = check(request, form, file.read_text(encoding="utf-8"))
                results.append(found)
                missing = [k for k in ("drawn", "chart", "numbers") if not found[k]]
                if missing:
                    wrong.append(
                        f"{file.name}: not {missing[0]}. {found['problem'][:200]}"
                    )
        counts = [sum(r[key] for r in results) for key in ("drawn", "chart", "numbers")]
        good = sum(r["drawn"] and r["chart"] and r["numbers"] for r in results)
        cells = [form, len(results), *counts, good]
        lines.append(f"| {' | '.join(map(str, cells))} |")
    return "\n".join([*lines, "", *wrong])


def main() -> None:
    """Read the command line."""
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("show").add_argument("form", choices=FORMS)
    asking = commands.add_parser("ask")
    asking.add_argument("folder", type=Path)
    asking.add_argument("--model", default="haiku")
    asking.add_argument("--runs", type=int, default=3)
    asking.add_argument("--jobs", type=int, default=4)
    commands.add_parser("score").add_argument("folder", type=Path)
    options = parser.parse_args()
    if options.command == "show":
        print(instructions(options.form))
    elif options.command == "ask":
        ask(options.folder, options.model, options.runs, options.jobs)
    else:
        print(score(options.folder))


if __name__ == "__main__":
    main()
