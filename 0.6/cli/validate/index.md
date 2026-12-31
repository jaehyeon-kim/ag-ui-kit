# ag-ui-kit validate

`ag-ui-kit validate` checks a card in a JSON file, and prints each mistake with its place in the card. It needs no extra:

```bash
ag-ui-kit validate card.json
```

[Check a Card](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/#check-a-card) shows a card with a mistake and what the command prints.

______________________________________________________________________

## Help

```text
Usage: ag-ui-kit validate [OPTIONS] {FILE}

 Check that the card in FILE is valid.

 Prints each mistake with its place in the card, what was expected
 and what was given. Exits with 1 when there is a mistake, and with 2
 when FILE cannot be read.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    FILE      <path>  A JSON file with a card, or with one widget.      │
│                        [required]                                        │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --json        <bool>  Print the result as a JSON document.               │
│ --help        <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Check a card

   $ ag-ui-kit validate card.json


   # The same result as a JSON document, for a script

   $ ag-ui-kit validate card.json --json
```
