# Security Policy

## Supported Versions

Only the newest 0.x release is supported. A fix, including a security fix, ships in a new release.

## What Is Not a Vulnerability

- **An open page:** the page of `ag_ui_kit.web.run` has no login. It listens on `127.0.0.1` unless you give another `host`, and then anyone who reaches the port can talk to your agent. Put a login in front of it.
- **What your own code does:** front-end tools, actions and native components are Python functions of your application, and they run with its rights. An agent chooses the arguments of a front-end tool, so check them, or ask the user first with `@frontend_tool(approval=True)`.
- **A picture in a card:** a card function of your application can put a picture from another address into a card. The browser loads it, so that address sees the request. A picture in the Markdown of an agent is only a link, which loads nothing by itself.
- **A live agent:** `ag-ui-kit mcp --allow-changes` lets an AI assistant send a message to an agent, which runs that agent's tools. Without the option, no tool of the server sends anything.

These are vulnerabilities: text of an agent or a tool that runs as code in the browser, covers or imitates the controls of the page, loads something from another address without a click, or controls the terminal, a front-end tool or action that runs without the approval it asks for, a value of `headers` in an error or on the screen, and an event that passes the size limit of the client.

## Report a Vulnerability

Report a vulnerability privately, not in a public issue. On the [Security tab](https://github.com/jaehyeon-kim/ag-ui-kit/security) of jaehyeon-kim/ag-ui-kit, choose **Report a vulnerability**, which opens a private report that only the maintainer can read. Give the ag-ui-kit version, what an attacker can do, and the steps or a script that shows it.

When the vulnerability is confirmed, the fix ships in a new release, and a GitHub security advisory describes it.
