# ag-ui-kit ask

`ag-ui-kit ask` sends one question to the agent at an AG-UI address, prints the answer and ends. It suits a script, and needs no extra:

```bash
ag-ui-kit ask http://127.0.0.1:8000 "Which orders are late?"
```

```text
Orders 1041, 1042 and 1044 are **late**.
```

The answer goes to standard output as it arrives, in Markdown, and everything else to standard error. Without a question, or with `-`, the command reads it from standard input.

______________________________________________________________________

## Output and Headers

- **`--json`** prints one JSON document at the end, with `status`, `answer`, `error`, `approvals`, `tools` and `usage`.
- **`--headers-file`** names a file with a line `Name: value` for each header that the agent needs. The variable `AG_UI_KIT_HEADERS_FILE` names the file too, and `AG_UI_KIT_HEADERS` holds the lines themselves. Both together are an error with the exit code 2.

______________________________________________________________________

## Exit Codes

| Exit code | Meaning                                                                                               |
| --------- | ----------------------------------------------------------------------------------------------------- |
| 0         | the agent answered                                                                                    |
| 1         | the run failed, or the agent stopped it                                                               |
| 2         | the command cannot start, for example without a question                                              |
| 3         | the agent asks for an approval. The command names the tool and its arguments, and nothing is approved |

______________________________________________________________________

## Help

```text
Usage: ag-ui-kit ask [OPTIONS] {URL} [QUESTION]

 Ask the AG-UI agent at URL one question and print its answer.

 The answer goes to standard output as it arrives, and everything
 else to standard error. With --json, one document at the end holds
 the answer, the tool calls and the tokens. Exits with 1 when the run
 fails, with 2 when the command cannot start, and with 3 when the
 agent asks for an approval. Nothing is approved then.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    URL           <str>  Address of the agent's AG-UI endpoint, with    │
│                           http:// or https://.                           │
│                           [required]                                     │
│      QUESTION      <str>  The question. Without it, or with -, it is     │
│                           read from standard input.                      │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --json                <bool>  Print the result as a JSON document.       │
│ --headers-file        <path>  File with a line Name: value for each      │
│                               header that the agent needs, such as a     │
│                               token. The variable AG_UI_KIT_HEADERS      │
│                               holds the same lines.                      │
│                               [env var: AG_UI_KIT_HEADERS_FILE]          │
│ --help                <bool>  Show this message and exit.                │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Print the answer as it arrives

   $ ag-ui-kit ask http://127.0.0.1:8000/ "Which orders are late?"


   # Take the question from a file, and give a script the whole result

   $ ag-ui-kit ask http://127.0.0.1:8000/ --json < question.txt
```
