---
tags: [ag-ui-kit]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

agent.py holds my Pydantic AI agent. In cards.py, write what shows the orders that it finds as a table with the headings Order, Customer and Days late in an ag-ui-kit chat. It must also work on a day without late orders. Write a test for it and run it. `py/bin/python` has the packages you may use. There is no network.
