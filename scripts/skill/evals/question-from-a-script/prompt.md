---
tags: [ag-ui-kit]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

agent_server.py serves my agent over AG-UI at http://127.0.0.1:8000/. Write report.sh, which a scheduled job runs each morning: it asks the agent "Which orders are late?" and saves the answer in late.txt. When the agent cannot be reached or its run fails, late.txt must keep its old text and report.sh must end with an error. When the agent asks for an approval, report.sh must end with exit code 3 and say so. `py/bin` has the programs and the Python you may use. No program can open a port here, so the server cannot run: try report.sh against the address that nobody answers, with an old late.txt in place, and then with a stand-in for the program that asks the agent.
