"""The form with which a customer returns an order, and a chart, as A2UI."""

REASONS = [
    {"label": "It is damaged", "value": "damaged"},
    {"label": "It is the wrong size", "value": "size"},
    {"label": "I changed my mind", "value": "mind"},
]

# --8<-- [start:form]
COMPONENTS = [
    {
        "id": "root",
        "component": "Column",
        "children": ["title", "parts"],
    },
    {"id": "title", "component": "Text", "text": "Return order 1042", "variant": "h2"},
    {
        "id": "parts",
        "component": "Tabs",
        "tabs": [
            {"title": "Form", "child": "form"},
            {"title": "Refund", "child": "refund"},
        ],
    },
    {
        "id": "refund",
        "component": "BarChart",
        "title": "Days until the money is back",
        "unit": "days",
        "data": [
            {"way": "Voucher", "days": 2},
            {"way": "Card", "days": 3},
            {"way": "Bank transfer", "days": 5},
        ],
    },
    {
        "id": "form",
        "component": "Column",
        "children": ["reason", "date", "note", "send"],
    },
    {
        "id": "reason",
        "component": "ChoicePicker",
        "label": "Why do you return it?",
        "options": REASONS,
        "value": {"@path": "/reason"},
    },
    {
        "id": "date",
        "component": "DateTimeInput",
        "label": "Pick-up day",
        "enableDate": True,
        "value": {"@path": "/date"},
    },
    {
        "id": "note",
        "component": "TextField",
        "label": "What happened?",
        "value": {"@path": "/note"},
        "@checks": [
            {
                "condition": {
                    "@call": "required",
                    "args": {"value": {"@path": "/note"}},
                },
                "message": "Write a few words.",
            }
        ],
    },
    {
        "id": "send",
        "component": "Button",
        "variant": "primary",
        "child": "send-text",
        "action": {
            "event": {
                "name": "return_order",
                "context": {
                    "reason": {"@path": "/reason"},
                    "date": {"@path": "/date"},
                    "note": {"@path": "/note"},
                },
            }
        },
    },
    {"id": "send-text", "component": "Text", "text": "Send the return"},
]

surface = {"surfaceId": "return-1042"}
FORM = {
    "a2ui_operations": [
        {"version": "1.0", "createSurface": surface},
        {
            "version": "1.0",
            "updateComponents": {**surface, "components": COMPONENTS},
        },
        {
            "version": "1.0",
            "updateDataModel": {
                **surface,
                "value": {"reason": ["damaged"], "date": "2026-12-30", "note": ""},
            },
        },
    ]
}
# --8<-- [end:form]
