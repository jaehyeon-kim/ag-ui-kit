---
tags: [ag-ui-kit]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

agent.py holds my Pydantic AI agent. In cards.py, write what shows the result of its tool in an ag-ui-kit chat: the number of orders and the mean wait as figures with their change, where a shorter wait is better, and below them the wait of each hour as a line. One hour has no number. Below that, the user plans the next shift with a day, which has to be given, and a number of packers from 1 to 12. The button Plan sends both, and the button Cancel also works when the day is empty. Write a test that shows what both buttons do with an empty day, and run it. `py/bin/python` has the packages you may use. There is no network.
