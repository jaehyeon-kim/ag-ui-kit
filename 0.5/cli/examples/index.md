# ag-ui-kit examples

`ag-ui-kit examples` lists the [example applications](https://jaehyeon.me/ag-ui-kit/latest/examples/index.md) and downloads one of them from GitHub, in the version of the installed package. It needs no extra:

```bash
ag-ui-kit examples list
ag-ui-kit examples get support-desk
```

`get` writes the files into a folder with the name of the example, and prints the commands that install and start it.

______________________________________________________________________

## ag-ui-kit examples list

```text
Usage: ag-ui-kit examples list [OPTIONS]

 List the examples, with what each shows.

 Each needs Docker, and Ollama or the key of a model in the cloud.

╭─ Options ────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # List the examples, with what each shows

   $ ag-ui-kit examples list
```

______________________________________________________________________

## ag-ui-kit examples get

```text
Usage: ag-ui-kit examples get [OPTIONS] {name}

 Download the example NAME into a folder of that name.

 The folder is an application of its own, with a requirements.txt.
 The commands that install and start it are printed at the end.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    name      <str>  The example, as `ag-ui-kit examples` lists it.     │
│                       [required]                                         │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --dest         <path>  The folder in which the folder NAME is made.      │
│                        [default: .]                                      │
│ --ref          <str>   A git tag or branch. Defaults to the tag of the   │
│                        installed release.                                │
│ --force        <bool>  Replace files that are already there.             │
│ --help         <bool>  Show this message and exit.                       │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Download an example into the folder support-desk

   $ ag-ui-kit examples get support-desk


   # Download it into another folder, from the main branch

   $ ag-ui-kit examples get support-desk --dest work --ref main
```

______________________________________________________________________

## Help

```text
Usage: ag-ui-kit examples [OPTIONS] COMMAND [ARGS]...

 List the examples, or download one at the version you have installed.

╭─ Options ────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────╮
│ list  List the examples, with what each shows.                           │
│ get   Download the example NAME into a folder of that name.              │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # List the examples

   $ ag-ui-kit examples list


   # Download one into the folder support-desk

   $ ag-ui-kit examples get support-desk
```
