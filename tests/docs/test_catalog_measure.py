"""The measurement of the widget catalog judges the answers of a model without calling one."""

import json

import pytest
from docs_helpers import REPO, load

from ag_ui_kit import Catalog

measure = load("measure", REPO / "scripts" / "skill" / "catalog" / "measure.py")
WEIGHTS = [{"x": 1, "y": 4}, {"x": 2.5, "y": 6}, {"x": 8, "y": 11}]
# A right answer for one request of each kind, in the fields of `separate`
RIGHT = {
    "bar-3": {
        "labels": ["May", "June"],
        "series": [
            {"name": "North Post", "values": [120, 135]},
            {"name": "Quick Van", "values": [80, 64]},
        ],
        "stacked": True,
    },
    "line-5": {
        "labels": ["Jan", "Feb", "Mar", "Apr"],
        "series": [{"name": "Visitors", "values": [1200, 1350, None, 1610]}],
    },
    "pie-2": {
        "labels": ["Rent", "Staff", "Power"],
        "values": [40, 45, 15],
        "ring": False,
    },
    "scatter-1": {"series": [{"name": "Parcels", "points": WEIGHTS}]},
    "radar-4": {
        "labels": ["Taste", "Look", "Price"],
        "series": [{"name": "Product", "values": [4, 3, 5]}],
    },
    "gauge-1": {"value": 82, "max": 100},
    "heatmap-4": {
        "columns": ["Morning", "Evening"],
        "rows": ["Sat", "Sun"],
        "values": [[31, 12], [8, 3]],
    },
}
RENAMED = {"scatter": {"series": "points"}, "heatmap": {"values": "cells"}}


def _request(name):
    return next(r for r in measure.REQUESTS if r["name"] == name)


def _answer(name, form, **changes):
    """Write the right answer of a request in one of the two forms."""
    kind = name.partition("-")[0]
    chart = {"component": measure.KINDS[kind], **RIGHT[name], **changes}
    if form == "single":
        new = RENAMED.get(kind, {})
        chart = {new.get(key, key): value for key, value in chart.items()}
        chart |= {"component": "Chart", "kind": kind}
    root = {"id": "root", "component": "Card", "widgets": ["chart"]}
    return json.dumps({"components": [root, {"id": "chart", **chart}]})


def test_the_requests_ask_for_every_chart():
    requests = measure.REQUESTS
    assert len(requests) == len({r["name"] for r in requests}) == 40
    assert {r["chart"] for r in requests} == set(measure.KINDS.values())
    for request in requests:
        fields = Catalog().fields(request["chart"])
        assert set(request["settings"]) <= set(fields), request["name"]


def test_the_two_forms_differ_only_in_the_charts():
    separate, single = (
        measure.instructions(form).split("\n") for form in measure.FORMS
    )
    left = [line for line in separate if line not in single]
    assert [measure._name(line) for line in left] == list(measure.KINDS.values())
    assert [measure._name(line) for line in single if line not in separate] == ["Chart"]


def test_the_single_chart_has_every_field_of_the_seven():
    for kind, name in measure.KINDS.items():
        for field in Catalog().fields(name):
            shown = RENAMED.get(kind, {}).get(field, field)
            assert f" {shown}?: " in measure.SINGLE, f"{name}.{field}"


@pytest.mark.parametrize("form", ["separate", "single"])
@pytest.mark.parametrize("name", RIGHT)
def test_a_right_answer_counts(name, form):
    found = measure.check(_request(name), form, f"```json\n{_answer(name, form)}\n```")
    assert found == {"drawn": True, "chart": True, "numbers": True, "problem": ""}


@pytest.mark.parametrize("form", ["separate", "single"])
def test_a_wrong_answer_does_not_count(form):
    def check(name, answer):
        return measure.check(_request(name), form, answer)

    plain = check("bar-3", _answer("bar-3", form, stacked=False))
    assert (plain["drawn"], plain["chart"]) == (True, False)
    short = check("pie-2", _answer("pie-2", form, values=[40, 45, None]))
    assert (short["chart"], short["numbers"]) == (True, False)
    made_up = [{"name": "Visitors", "values": [1200, 1350, 0, 1610]}]
    assert not check("line-5", _answer("line-5", form, series=made_up))["numbers"]
    limits = [{"value": 12, "style": "normal"}, {"value": 14, "style": "danger"}]
    dial = {"value": 11, "max": 16, "limits": limits}
    assert not check("gauge-3", _answer("gauge-1", form, **dial))["chart"]
    limits[0]["style"] = "warning"
    assert check("gauge-3", _answer("gauge-1", form, **dial))["chart"]
    other = check("line-5", _answer("line-5", form, horizontal=True))
    assert "horizontal" in other["problem"]
    for text in (
        "Here is your card.",
        "[]",
        '{"components": 5}',
        '{"components": [5]}',
    ):
        assert not check("bar-3", text)["drawn"]


def test_the_score_names_each_answer_that_fails(tmp_path):
    (tmp_path / "bar-3.single.1.txt").write_text(_answer("bar-3", "single"))
    (tmp_path / "bar-3.separate.1.txt").write_text("Sorry")
    table = measure.score(tmp_path)
    assert "| single | 1 | 1 | 1 | 1 | 1 |" in table
    assert "| separate | 1 | 0 | 0 | 0 | 0 |" in table
    assert "bar-3.separate.1.txt: not drawn" in table


def test_asking_goes_on_where_it_stopped(tmp_path, monkeypatch):
    """Each answer is a file, and the model gets no tools and no settings."""
    calls = []

    def run(command, **options):
        calls.append(command)
        return measure.subprocess.CompletedProcess(command, 0, options["input"], "")

    monkeypatch.setattr(measure.subprocess, "run", run)
    (tmp_path / "bar-1.single.1.txt").write_text("kept")
    measure.ask(tmp_path, "haiku", runs=1, jobs=1)
    assert len(calls) == 79
    assert (tmp_path / "bar-1.single.1.txt").read_text() == "kept"
    assert len(list(tmp_path.iterdir())) == 80
    assert all(call[call.index("--tools") + 1] == "" for call in calls)
