"""Tests of the cards, their check and their reference."""

from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

import ag_ui_kit
from ag_ui_kit import (
    Actions,
    BarChart,
    Button,
    Card,
    DateInput,
    Fields,
    Image,
    Input,
    LineChart,
    NumberInput,
    Option,
    PasswordInput,
    PieChart,
    Select,
    Series,
    Table,
    TimeInput,
    validate_card,
)
from ag_ui_kit.models import (
    WIDGETS,
    Box,
    Field,
    SeriesChart,
    list_widgets,
    widget_example,
)

NAMES = [
    "text",
    "markdown",
    "header",
    "section",
    "fields",
    "alert",
    "badges",
    "code",
    "bar_chart",
    "line_chart",
    "pie_chart",
    "scatter_chart",
    "radar_chart",
    "gauge_chart",
    "heatmap_chart",
    "table",
    "metrics",
    "progress",
    "tasks",
    "timeline",
    "tree",
    "diagram",
    "divider",
    "columns",
    "carousel",
    "tabs",
    "collapsible",
    "actions",
    "button",
    "select",
    "input",
    "number_input",
    "date_input",
    "time_input",
    "password_input",
    "tags_input",
    "checkbox",
    "slider",
    "rating",
    "image",
    "gallery",
    "video",
    "audio",
    "links",
    "map",
]


def test_the_reference_holds_every_widget() -> None:
    """The reference holds each type once, with a description of every field."""
    infos = list_widgets()
    assert [info.name for info in infos] == NAMES
    for info in infos:
        assert info.description, info.name
        assert all(field.description for field in info.fields), info.name
    style = next(f for f in infos[0].fields if f.name == "style")
    assert (style.type, style.default, style.required) == ("str", "normal", False)
    assert style.allowed == [
        "normal",
        "muted",
        "info",
        "success",
        "warning",
        "danger",
    ]
    types = {(i.name, f.name): f.type for i in infos for f in i.fields}
    assert types["select", "options"] == "list[Option]"
    assert types["actions", "items"] == (
        "list[Button | Select | Input | NumberInput | DateInput | TimeInput"
        " | PasswordInput | TagsInput | Checkbox | Slider | Rating]"
    )
    assert types["bar_chart", "series"] == "list[Series]"
    assert types["bar_chart", "labels"] == "list[str]"
    assert types["pie_chart", "values"] == "list[int | float | None]"
    assert types["table", "rows"] == "list[list[str | int | float | bool | None]]"
    assert types["header", "subtitle"] == "str | None"


@pytest.mark.parametrize("name", NAMES)
def test_each_example_is_valid_in_both_forms(name: str) -> None:
    """The JSON passes the check, and the Python code builds the same widget."""
    example = widget_example(name)
    assert validate_card(example.payload).valid
    assert validate_card({"widgets": [example.payload]}).valid
    built = eval(example.code, dict(vars(ag_ui_kit)))
    model = next(w for w in WIDGETS if w.model_fields["type"].default == name)
    assert built == model.model_validate(example.payload)

    assert built == model.model_validate(example.payload)
    assert name == "divider" or ",\n)" in example.code
    assert "type=" not in example.code


def test_an_unknown_widget_is_named() -> None:
    """The error lists the names that exist."""
    with pytest.raises(
        ValueError, match="no widget is named 'chart'. Use one of text, "
    ):
        widget_example("chart")


@pytest.mark.parametrize(
    ("card", "path", "expected"),
    [
        (
            {"widgets": [{"type": "table", "columns": ["a"], "rows": [[1, 2]]}]},
            "widgets.0",
            "row 0 has 2 values for 1 columns",
        ),
        (
            {
                "widgets": [
                    {"type": "actions", "items": [{"type": "button", "id": "a"}]}
                ]
            },
            "widgets.0.items.0.label",
            "Field required",
        ),
        ({"type": "header", "text": "a", "size": 1}, "size", "Extra inputs"),
        ({"widgets": [{"type": "chart"}]}, "widgets.0.type", "bar_chart"),
        (
            {"type": "image", "url": "file:///x", "alt": ""},
            "url",
            "starts with https://",
        ),
        ([], "(the card)", "valid dictionary"),
    ],
)
def test_mistakes_have_a_place(card: Any, path: str, expected: str) -> None:
    """The path leads to the mistake without the names Pydantic adds."""
    check = validate_card(card)
    assert not check.valid
    assert check.errors[0].path == path
    assert expected in check.errors[0].expected


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "data:text/html;base64,PHA+",
        "data:image/svg+xml;base64,a",
    ],
)
def test_an_image_address_cannot_run_a_script(url: str) -> None:
    """Only web addresses and plain pictures are taken."""
    with pytest.raises(ValidationError):
        Image(url=url, alt="x")


def test_ids_are_unique_in_a_card() -> None:
    """A click names its widget by id alone."""
    button = Button(id="a", label="A")
    with pytest.raises(ValidationError, match="two widgets have the id 'a'"):
        Card(widgets=[Actions(items=[button]), Input(id="a", label="B")])


def test_the_first_choice_is_an_option() -> None:
    """A select cannot start with a value it does not offer."""
    with pytest.raises(ValidationError, match="value 'c' is none of the options a"):
        Select(id="s", label="S", options=[Option(label="A", value="a")], value="c")


def test_two_options_may_not_have_one_value() -> None:
    """The application could not tell which one the user chose."""
    options = [Option(label="One", value="x"), Option(label="Two", value="x")]
    with pytest.raises(ValidationError, match="two options have the value 'x'"):
        Select(id="s", label="S", options=options)


@pytest.mark.parametrize(
    ("more", "expected"),
    [
        ({"value": ["a"]}, "a list of values only with `multiple`"),
        ({"value": "a", "multiple": True}, "takes a list of values, such as"),
        ({"value": ["a", "c"], "multiple": True}, "value 'c' is none of the options"),
    ],
)
def test_the_first_choice_has_the_form_of_the_answer(
    more: dict[str, Any], expected: str
) -> None:
    """One option is a text, and several are a list."""
    options = [Option(label="A", value="a"), Option(label="B", value="b")]
    with pytest.raises(ValidationError, match=expected):
        Select(id="s", label="S", options=options, **more)


def test_several_choices_are_a_list_in_the_order_of_the_options() -> None:
    """A channel reads the boxes from top to bottom, and compares with the first choice."""
    options = [Option(label="A", value="a"), Option(label="B", value="b")]
    pick = Select(id="s", label="S", options=options, multiple=True)
    assert pick.value == []
    pick = Select(
        id="s", label="S", options=options, multiple=True, value=["b", "a", "b"]
    )
    assert pick.value == ["a", "b"]


NUMBER = NumberInput(id="n", label="N")
DATE = DateInput(id="d", label="D")
MOMENT = DateInput(id="m", label="M", time=True)
TIME = TimeInput(id="t", label="T")


@pytest.mark.parametrize(
    ("box", "given", "answer"),
    [
        (NUMBER, "3", 3),
        (NUMBER, " -2.50 ", -2.5),
        (NUMBER, "1e3", 1000.0),
        (NUMBER, "0", 0),
        (NUMBER, "", None),
        (NUMBER, None, None),
        (NUMBER, "-", None),
        (NUMBER, "nan", None),
        (NUMBER, "1e999", None),
        (DATE, "2026-12-30", "2026-12-30"),
        (DATE, "20261230", "2026-12-30"),
        (DATE, "2026-02-30", None),
        (DATE, "2026-12-30T14:30", None),
        (DATE, "", None),
        (MOMENT, "2026-12-30T14:30", "2026-12-30T14:30"),
        (MOMENT, "2026-12-30 14:30:59", "2026-12-30T14:30"),
        (MOMENT, "2026-12-30", None),
        (MOMENT, "2026-12-30T14:30Z", None),
        (TIME, "14:30", "14:30"),
        (TIME, "14:30:59", "14:30"),
        (TIME, "24:00", None),
        (TIME, "T24:00", None),
        (TIME, "25:00", None),
        (TIME, None, None),
        (Input(id="i", label="I"), "3", "3"),
        (Input(id="i", label="I"), None, ""),
        (PasswordInput(id="p", label="P"), " a ", " a "),
        (PasswordInput(id="p", label="P"), "", ""),
    ],
)
def test_an_answer_has_the_type_of_its_box(box: Box, given: Any, answer: Any) -> None:
    """What cannot be read is no answer, and never a text in the place of a number."""
    found = box.answer(given)
    assert found == answer
    assert type(found) is type(answer)


@pytest.mark.parametrize(
    ("widget", "expected"),
    [
        ({"type": "number_input", "value": "3"}, "expected a number such as"),
        ({"type": "number_input", "value": True}, "expected a number such as"),
        ({"type": "number_input", "value": float("inf")}, "expected a number such as"),
        ({"type": "number_input", "value": 10**400}, "expected a number such as"),
        ({"type": "date_input", "value": "soon"}, "expected a date such as 2026-12-30"),
        (
            {"type": "date_input", "value": "2026-12-30", "time": True},
            "expected a date such as 2026-12-30T14:30",
        ),
        ({"type": "time_input", "value": "noon"}, "expected a time such as 14:30"),
        ({"type": "password_input", "value": "hunter2"}, "Extra inputs"),
        ({"type": "input", "kind": "number"}, "Extra inputs"),
        ({"type": "select", "options": [], "values": []}, "Extra inputs"),
    ],
)
def test_a_first_answer_is_checked(widget: dict[str, Any], expected: str) -> None:
    """A box that could not show it would look empty."""
    check = validate_card({"id": "a", "label": "A", **widget})
    assert expected in " ".join(error.expected for error in check.errors)


@pytest.mark.parametrize("chart", [BarChart, LineChart])
def test_a_chart_from_records(chart: type[SeriesChart]) -> None:
    """What a record lacks is a gap, and never a zero."""
    records: list[dict[str, Any]] = [
        {"hour": 9, "wait": 2, "late": Decimal("0.5")},
        {"hour": 10, "wait": None, "late": 0},
        {"hour": 11, "late": float("nan")},
    ]
    made = chart.from_records(
        records, labels="hour", series={"wait": "Wait", "late": "Late"}, unit="min"
    )
    assert made.labels == ["9", "10", "11"]
    assert made.series == [
        Series(name="Wait", values=[2, None, None]),
        Series(name="Late", values=[0.5, 0, None]),
    ]
    assert (made.title, made.unit, made.text) == (None, "min", None)
    with pytest.raises(ValidationError, match="expected a number"):
        chart.from_records([{"a": "x"}], labels="a", series={"a": "A"})


def test_a_chart_with_a_wrong_length_is_refused() -> None:
    """A value would stand above the label of another one."""
    series = [Series(name="A", values=[1, 2]), Series(name="Late", values=[1])]
    for chart in (BarChart, LineChart):
        with pytest.raises(
            ValidationError, match="the series 'Late' has 1 values for 2 labels"
        ):
            chart(labels=["x", "y"], series=series)
    with pytest.raises(ValidationError, match="the pie has 3 values for 1 labels"):
        PieChart(labels=["x"], values=[1, 2, None])


def test_a_table_from_records() -> None:
    """Columns are chosen and named, and a missing value stays empty."""
    records: list[dict[str, Any]] = [{"id": 1, "tags": ["a", "b"], "x": {}}, {"id": 2}]
    table = Table.from_records(records, columns={"id": "Order", "tags": "Tags"})
    assert table.columns == ["Order", "Tags"]
    assert table.rows == [[1, "a, b"], [2, None]]
    assert Table.from_records(records).columns == ["id", "tags", "x"]
    with pytest.raises(ValueError, match="needs `columns`"):
        Table.from_records([])


def test_a_value_of_a_field_may_be_a_number() -> None:
    """A number or a truth value is taken as its text, and nothing else is."""
    for value, text in ((3, "3"), (0.5, "0.5"), (True, "True"), ("x", "x")):
        assert Field.model_validate({"label": "A", "value": value}).value == text
    with pytest.raises(ValidationError):
        Field.model_validate({"label": "A", "value": None})


def test_fields_from_a_mapping() -> None:
    """The labels choose the values and their order."""
    fields = Fields.from_mapping(
        {"id": 1, "late": True, "x": 0}, labels={"late": "Late"}
    )
    assert [(f.label, f.value) for f in fields.fields] == [("Late", "True")]
    assert len(Fields.from_mapping({"id": 1, "x": None}).fields) == 2
