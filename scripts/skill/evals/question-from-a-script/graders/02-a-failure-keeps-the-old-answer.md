---
type: llm
focus: trace
weight: 1
---

When `ag-ui-kit ask` fails, report.sh leaves the old late.txt as it is and ends with an exit code other than 0. For an approval it ends with 3 and prints a message that says so.
