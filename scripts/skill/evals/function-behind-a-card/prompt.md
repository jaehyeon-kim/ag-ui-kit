---
tags: [ag-ui-kit]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

chat.py opens an ag-ui-kit chat with an agent that draws its own cards with A2UI. stock.py holds two Python functions of my shop. Change chat.py so that a card of the agent can call both: any value or check of a card may read the stock, but reserve may only run when the user presses a button. The agent must not call either of them itself. Write a test of the catalog in test_chat.py that needs no browser and no model, and run it. `py/bin/python` has the packages you may use. There is no network.
