"""Tests of the cards, their check and their reference."""

from typing import Any

import pytest
from pydantic import ValidationError

import ag_ui_kit
from ag_ui_kit import (
    Actions,
    Button,
    Card,
    Fields,
    Image,
    Input,
    Option,
    Select,
    Table,
    validate_card,
)
from ag_ui_kit.models import WIDGETS, Field, list_widgets, widget_example

NAMES = [
    "text",
    "markdown",
    "header",
    "section",
    "fields",
    "image",
    "divider",
    "actions",
    "button",
    "select",
    "input",
    "table",
]


def test_there_are_twelve_widgets() -> None:
    """The reference holds each type once, with a description of every field."""
    infos = list_widgets()
    assert [info.name for info in infos] == NAMES
    for info in infos:
        assert info.description, info.name
        assert all(field.description for field in info.fields), info.name
    style = next(f for f in infos[0].fields if f.name == "style")
    assert (style.type, style.default, style.required) == ("str", "normal", False)
    assert style.allowed == ["normal", "muted", "success", "warning", "danger"]
    types = {f.name: f.type for info in infos for f in info.fields}
    assert types["options"] == "list[Option]"
    assert types["items"] == "list[Button | Select | Input]"
    assert types["rows"] == "list[list[str | int | float | bool | None]]"
    assert types["subtitle"] == "str | None"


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
        ({"widgets": [{"type": "chart"}]}, "widgets.0", "expected tags"),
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
