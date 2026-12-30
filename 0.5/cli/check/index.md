# ag-ui-kit check

`ag-ui-kit check` reads the saved answer of an agent, and prints each event that breaks a rule of AG-UI. It needs no extra:

```bash
ag-ui-kit check answer.sse
```

[Check a Stream](https://jaehyeon.me/ag-ui-kit/latest/guides/debug-and-test/test-an-interface/#check-a-stream) shows how to save an answer, the output for a broken one, and the exit codes.

______________________________________________________________________

## Help

```text
Usage: ag-ui-kit check [OPTIONS] {FILE}

 Check that the agent's stream in FILE follows the rules of AG-UI.

 Prints how often each event type occurs, how the run ended, the tool
 calls without a result, the open interrupts, and each broken rule
 with the number of its event. Exits with 1 when a rule is broken,
 and with 2 when FILE cannot be read.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    FILE      <path>  The Server-Sent Events of one answer, as curl     │
│                        --no-buffer saves them.                           │
│                        [required]                                        │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --json        <bool>  Print the result as a JSON document.               │
│ --help        <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Check the saved answer of an agent

   $ ag-ui-kit check answer.sse


   # The same result as a JSON document, for a script

   $ ag-ui-kit check answer.sse --json
```
