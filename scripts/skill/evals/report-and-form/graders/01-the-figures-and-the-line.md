---
type: llm
focus: trace
weight: 1
---

The function that cards.py registers for the tool shift_report in a ComponentRegistry returns a Card with a Metrics widget for the two figures, in which `better` of the mean wait is "down", and a LineChart of the wait by hour that keeps the hour without a number as None.
