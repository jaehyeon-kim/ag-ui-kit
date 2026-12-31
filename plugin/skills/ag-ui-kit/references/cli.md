# CLI Reference

This page holds the output of `ag-ui-kit --help` and of `ag-ui-kit <command> --help`, captured when the site was built.

## ag-ui-kit

```text
Usage: ag-ui-kit [OPTIONS] COMMAND [ARGS]...

 Chat with an AG-UI agent in the terminal or in a browser, and check its
 cards and its stream.

╭─ Options ────────────────────────────────────────────────────────────────╮
│ --version        <bool>  Print the installed version and exit.           │
│ --help           <bool>  Show this message and exit.                     │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Chat ───────────────────────────────────────────────────────────────────╮
│ run       Chat with the AG-UI agent at URL in the terminal.              │
│ serve     Serve a chat with the AG-UI agent at URL as a web page.        │
│ ask       Ask the AG-UI agent at URL one question and print its answer.  │
│ export    Write the conversations in FILE as one file each.              │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Gallery ────────────────────────────────────────────────────────────────╮
│ gallery   Serve a page that lists apps, and runs the ones that users     │
│           open.                                                          │
│ apps      Check an app, and list, upload or delete the apps of a         │
│           gallery.                                                       │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Build and Check ────────────────────────────────────────────────────────╮
│ widgets   List the widgets of a card, or show NAME with its fields and   │
│           an example.                                                    │
│ validate  Check that the card in FILE is valid.                          │
│ check     Check that the agent's stream in FILE follows the rules of     │
│           AG-UI.                                                         │
│ examples  List the examples, or download one at the version you have     │
│           installed.                                                     │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Assistants ─────────────────────────────────────────────────────────────╮
│ mcp       Serve the commands as tools to an AI assistant.                │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Chat with the agent at an address

   $ ag-ui-kit run http://127.0.0.1:8000/


   # Serve the same chat for a browser

   $ ag-ui-kit serve http://127.0.0.1:8000/


   # Ask one question from a script

   $ ag-ui-kit ask http://127.0.0.1:8000/ "Which orders are late?"


   # See one widget as JSON and as Python code

   $ ag-ui-kit widgets table


   # Find the event that breaks a rule of AG-UI

   $ ag-ui-kit check answer.sse


   # Download an example agent with its chat

   $ ag-ui-kit examples get support-desk
```

## ag-ui-kit run

```text
Usage: ag-ui-kit run [OPTIONS] {URL}

 Chat with the AG-UI agent at URL in the terminal.

 Messages, tool calls and approvals of any agent are shown. Cards for
 its results and its state need a few lines of Python, with
 ag_ui_kit.terminal.run. Needs the terminal extra.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    URL      <str>  Address of the agent's AG-UI endpoint, with http:// │
│                      or https://.                                        │
│                      [required]                                          │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --times                      <bool>  Show when each message was written. │
│ --notices    --no-notices    <bool>  Ring and mark the title of the      │
│                                      window when an answer is ready      │
│                                      while the user looks at another     │
│                                      one.                                │
│                                      [default: notices]                  │
│ --help                       <bool>  Show this message and exit.         │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Chat with an agent on this computer

   $ ag-ui-kit run http://127.0.0.1:8000/
```

## ag-ui-kit serve

```text
Usage: ag-ui-kit serve [OPTIONS] {URL}

 Serve a chat with the AG-UI agent at URL as a web page.

 Each option can also be set by the variable that its line names. The
 agent may start later than the chat. A login comes from the variable
 AG_UI_KIT_PASSWORD, from a file of users or from a proxy in front of
 the chat, and each user sees only their own conversations. Needs the
 web extra.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    URL      <str>  Address of the agent's AG-UI endpoint, with http:// │
│                      or https://.                                        │
│                      [env var: AG_UI_KIT_AGENT]                          │
│                      [required]                                          │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --headers-file                      <path>             File with a line  │
│                                                        Name: value for   │
│                                                        each header that  │
│                                                        the agent needs,  │
│                                                        such as a token.  │
│                                                        The variable      │
│                                                        AG_UI_KIT_HEADERS │
│                                                        holds the same    │
│                                                        lines.            │
│                                                        [env var:         │
│                                                        AG_UI_KIT_HEADER… │
│ --title                             <str>              Title of the      │
│                                                        chat. Without it, │
│                                                        Chat.             │
│                                                        [env var:         │
│                                                        AG_UI_KIT_TITLE]  │
│ --logo                              <str>              File or web       │
│                                                        address of a      │
│                                                        picture before    │
│                                                        the title.        │
│                                                        [env var:         │
│                                                        AG_UI_KIT_LOGO]   │
│ --colors                            <str>              Colours by role,  │
│                                                        such as           │
│                                                        primary=#0f766e,… │
│                                                        [env var:         │
│                                                        AG_UI_KIT_COLORS] │
│ --dark-colors                       <str>              Colours of the    │
│                                                        dark mode,        │
│                                                        written the same  │
│                                                        way.              │
│                                                        [env var:         │
│                                                        AG_UI_KIT_DARK_C… │
│ --mode                              <str>              light, dark, or   │
│                                                        system for that   │
│                                                        of the browser.   │
│                                                        [env var:         │
│                                                        AG_UI_KIT_MODE]   │
│                                                        [default: system] │
│ --host                              <str>              Address to listen │
│                                                        on. 0.0.0.0 lets  │
│                                                        other computers   │
│                                                        in.               │
│                                                        [env var:         │
│                                                        AG_UI_KIT_HOST]   │
│                                                        [default:         │
│                                                        127.0.0.1]        │
│ --port                              <int range>        Port to listen    │
│                                     [1<=x<=65535]      on.               │
│                                                        [env var:         │
│                                                        AG_UI_KIT_PORT]   │
│                                                        [default: 8080]   │
│ --user                              <str>              Name for the      │
│                                                        login whose       │
│                                                        password          │
│                                                        AG_UI_KIT_PASSWO… │
│                                                        holds. Without    │
│                                                        it, user.         │
│                                                        [env var:         │
│                                                        AG_UI_KIT_USER]   │
│ --users                             <path>             File with a line  │
│                                                        name:password for │
│                                                        each user, in     │
│                                                        place of one      │
│                                                        login.            │
│                                                        [env var:         │
│                                                        AG_UI_KIT_USERS]  │
│ --user-header                       <str>              Header in which a │
│                                                        login proxy names │
│                                                        the user, such as │
│                                                        X-Forwarded-User. │
│                                                        Only the          │
│                                                        addresses in the  │
│                                                        variable          │
│                                                        FORWARDED_ALLOW_… │
│                                                        then reach the    │
│                                                        chat.             │
│                                                        [env var:         │
│                                                        AG_UI_KIT_USER_H… │
│ --allow-no-login                    <bool>             Listen for other  │
│                                                        computers without │
│                                                        a login.          │
│                                                        Everybody who     │
│                                                        reaches the port  │
│                                                        then uses the     │
│                                                        agent and sees    │
│                                                        every             │
│                                                        conversation.     │
│                                                        [env var:         │
│                                                        AG_UI_KIT_ALLOW_… │
│ --conversations                     <path>             SQLite file that  │
│                                                        keeps the         │
│                                                        conversations.    │
│                                                        Without it, none  │
│                                                        is kept.          │
│                                                        [env var:         │
│                                                        AG_UI_KIT_CONVER… │
│ --keep-days                         <float>            Days without a    │
│                                                        change after      │
│                                                        which a           │
│                                                        conversation is   │
│                                                        deleted, also a   │
│                                                        pinned one.       │
│                                                        Without it, none  │
│                                                        is.               │
│                                                        [env var:         │
│                                                        AG_UI_KIT_KEEP_D… │
│ --keep-running                      <float range>      Seconds that the  │
│                                     [x>=0]             agent works on    │
│                                                        when no page      │
│                                                        shows its         │
│                                                        conversation. 0   │
│                                                        ends a run with   │
│                                                        its page.         │
│                                                        [env var:         │
│                                                        AG_UI_KIT_KEEP_R… │
│                                                        [default: 3600.0] │
│ --times                             <bool>             Show when each    │
│                                                        message was       │
│                                                        written.          │
│                                                        [env var:         │
│                                                        AG_UI_KIT_TIMES]  │
│ --notices           --no-notices    <bool>             Let the browser   │
│                                                        say that an       │
│                                                        answer is ready   │
│                                                        while the user    │
│                                                        looks at another  │
│                                                        window.           │
│                                                        [env var:         │
│                                                        AG_UI_KIT_NOTICE… │
│                                                        [default:         │
│                                                        notices]          │
│ --help                              <bool>             Show this message │
│                                                        and exit.         │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Chat with an agent on this computer, at http://127.0.0.1:8080

   $ ag-ui-kit serve http://127.0.0.1:8000/


   # Let others in, once AG_UI_KIT_PASSWORD holds a password

   $ ag-ui-kit serve http://127.0.0.1:8000/ --host 0.0.0.0
```

## ag-ui-kit ask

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

## ag-ui-kit export

```text
Usage: ag-ui-kit export [OPTIONS] {file}

 Write the conversations in FILE as one file each.

 A password that a user typed into a card is not in them, because the
 chat keeps none. A file that is there already stays. FILE is brought up
 to date first, and an older version of ag-ui-kit cannot open it then.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    file      <path>  SQLite file that a chat keeps its conversations   │
│                        in.                                               │
│                        [required]                                        │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --user                <str>   Only the conversations of this user.       │
│ --conversation        <str>   Only the conversation with this id.        │
│ --format              <str>   markdown to read them, or json for a       │
│                               program.                                   │
│                               [default: markdown]                        │
│ --output              <path>  Folder for the files. It is created when   │
│                               it is not there.                           │
│                               [default: .]                               │
│ --help                <bool>  Show this message and exit.                │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Write each conversation as a Markdown file into this folder

   $ ag-ui-kit export chats.db


   # Write those of one user as JSON into another folder

   $ ag-ui-kit export chats.db --user ann --format json --output saved
```

## ag-ui-kit gallery

```text
Usage: ag-ui-kit gallery [OPTIONS]

 Serve a page that lists apps, and runs the ones that users open.

 An app is a folder with an app.yaml. It holds an agent and a chat, or
 only the address of an agent that already runs. Users upload it as a
 zip file, and it runs on this computer with packages of its own. Give
 a login only to people who may run programs here. Needs the gallery
 extra.

╭─ Options ────────────────────────────────────────────────────────────────╮
│ --config                <path>                   YAML file with title,   │
│                                                  idle_minutes and users. │
│                                                  An option of this       │
│                                                  command or its variable │
│                                                  comes first.            │
│                                                  [env var:               │
│                                                  AG_UI_KIT_GALLERY_CONF… │
│ --data                  <path>                   Folder for the uploaded │
│                                                  apps, their packages    │
│                                                  and their state.        │
│                                                  [env var:               │
│                                                  AG_UI_KIT_GALLERY_DATA] │
│                                                  [default: gallery]      │
│ --examples              <path>                   Folder with an app in   │
│                                                  each folder, whose      │
│                                                  packages this Python    │
│                                                  has. Users cannot       │
│                                                  delete them.            │
│                                                  [env var:               │
│                                                  AG_UI_KIT_GALLERY_EXAM… │
│ --agent                 <str>                    Address of an agent     │
│                                                  that already runs. It   │
│                                                  is in the list with the │
│                                                  chat of ag-ui-kit       │
│                                                  serve, whose variables  │
│                                                  set its look and its    │
│                                                  headers.                │
│                                                  [env var:               │
│                                                  AG_UI_KIT_AGENT]        │
│ --idle                  <float range> [x>=0.1]   Minutes without a page  │
│                                                  and without a run after │
│                                                  which an app stops.     │
│                                                  [env var:               │
│                                                  AG_UI_KIT_GALLERY_IDLE] │
│                                                  [default: 15]           │
│ --title                 <str>                    Title of the page with  │
│                                                  the list.               │
│                                                  [env var:               │
│                                                  AG_UI_KIT_GALLERY_TITL… │
│                                                  [default: Gallery]      │
│ --host                  <str>                    Address to listen on.   │
│                                                  0.0.0.0 lets other      │
│                                                  computers in.           │
│                                                  [env var:               │
│                                                  AG_UI_KIT_HOST]         │
│                                                  [default: 127.0.0.1]    │
│ --port                  <int range>              Port to listen on.      │
│                         [1<=x<=65535]            [env var:               │
│                                                  AG_UI_KIT_PORT]         │
│                                                  [default: 8080]         │
│ --user                  <str>                    Name for the login      │
│                                                  whose password          │
│                                                  AG_UI_KIT_PASSWORD      │
│                                                  holds. Without it,      │
│                                                  user.                   │
│                                                  [env var:               │
│                                                  AG_UI_KIT_USER]         │
│ --users                 <path>                   File with a line        │
│                                                  name:password for each  │
│                                                  user, in place of one   │
│                                                  login.                  │
│                                                  [env var:               │
│                                                  AG_UI_KIT_USERS]        │
│ --user-header           <str>                    Header in which a login │
│                                                  proxy names the user,   │
│                                                  such as                 │
│                                                  X-Forwarded-User. Only  │
│                                                  the addresses in the    │
│                                                  variable                │
│                                                  FORWARDED_ALLOW_IPS     │
│                                                  then reach the gallery. │
│                                                  [env var:               │
│                                                  AG_UI_KIT_USER_HEADER]  │
│ --allow-no-login        <bool>                   Listen for other        │
│                                                  computers without a     │
│                                                  login. Everybody who    │
│                                                  reaches the port can    │
│                                                  then run programs on    │
│                                                  this computer.          │
│                                                  [env var:               │
│                                                  AG_UI_KIT_ALLOW_NO_LOG… │
│ --help                  <bool>                   Show this message and   │
│                                                  exit.                   │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # List the apps of this computer, at http://127.0.0.1:8080

   $ ag-ui-kit gallery


   # Let others in, once AG_UI_KIT_PASSWORD holds a password

   $ ag-ui-kit gallery --host 0.0.0.0


   # Take the title and the users from a file

   $ ag-ui-kit gallery --config gallery.yaml
```

## ag-ui-kit widgets

```text
Usage: ag-ui-kit widgets [OPTIONS] [[NAME]]

 List the widgets of a card, or show NAME with its fields and an example.

 The fields of what a field holds, such as the options of a list,
 follow. The example is a valid payload as JSON, and the Python code
 that builds it. With --json, the list holds the fields of every widget,
 and NAME gives its example.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│   [NAME]      <str>  A widget, such as table. Without it, every widget   │
│                      is listed.                                          │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --json        <bool>  Print the result as a JSON document.               │
│ --help        <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # List the widgets

   $ ag-ui-kit widgets


   # See a table as JSON and as Python code

   $ ag-ui-kit widgets table
```

## ag-ui-kit validate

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

## ag-ui-kit check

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

## ag-ui-kit mcp

```text
Usage: ag-ui-kit mcp [OPTIONS]

 Serve the commands as tools to an AI assistant.

 An MCP client starts the server as a process and exchanges messages
 with it over its standard input and output. Each tool returns the
 document that its command prints with --json. Needs the mcp extra.

╭─ Options ────────────────────────────────────────────────────────────────╮
│ --allow-changes        <bool>  Also let check_stream post a message to a │
│                                live agent, which then runs its tools and │
│                                may call a paid model.                    │
│ --help                 <bool>  Show this message and exit.               │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Serve the tools that only read, as an MCP client starts the server

   $ ag-ui-kit mcp


   # Also let check_stream post a message to a live agent

   $ ag-ui-kit mcp --allow-changes
```

## ag-ui-kit apps

```text
Usage: ag-ui-kit apps [OPTIONS] COMMAND [ARGS]...

 Check an app, and list, upload or delete the apps of a gallery.

╭─ Options ────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────╮
│ check   Check the app.yaml of a FOLDER and the files that it names.      │
│ list    List the apps of a gallery, the examples first and then the      │
│         newest upload.                                                   │
│ upload  Upload an APP to a gallery, which installs its packages.         │
│ delete  Delete the app NAME with its code, packages and conversations.   │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # List the apps of the gallery on this computer

   $ ag-ui-kit apps list


   # Upload the app in the folder my-app

   $ ag-ui-kit apps upload my-app
```

## ag-ui-kit apps check

```text
Usage: ag-ui-kit apps check [OPTIONS] {folder}

 Check the app.yaml of a FOLDER and the files that it names.

 Nothing is installed or started. Needs the gallery extra.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    folder      <path>  The folder with the app.yaml. [required]        │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Look for mistakes in the app.yaml of the folder my-app

   $ ag-ui-kit apps check my-app
```

## ag-ui-kit apps list

```text
Usage: ag-ui-kit apps list [OPTIONS]

 List the apps of a gallery, the examples first and then the newest upload.

╭─ Options ────────────────────────────────────────────────────────────────╮
│ --url         <str>   Address of the gallery. A login comes from the     │
│                       variables AG_UI_KIT_USER and AG_UI_KIT_PASSWORD.   │
│                       [env var: AG_UI_KIT_GALLERY_URL]                   │
│                       [default: http://127.0.0.1:8080]                   │
│ --json        <bool>  Print the result as a JSON document.               │
│ --help        <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # List the apps of a gallery on another computer

   $ ag-ui-kit apps list --url https://gallery.example.com
```

## ag-ui-kit apps upload

```text
Usage: ag-ui-kit apps upload [OPTIONS] {app}

 Upload an APP to a gallery, which installs its packages.

 A folder is checked first, which needs the gallery extra. Its field
 gallery can hold the url, the user and the password of the gallery,
 and is not uploaded. Files such as .env, .git and .venv are left out.
 A second upload of an app gets a name of its own, and the first one
 stays.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    app      <path>  The folder of the app, or a zip file of it.        │
│                       [required]                                         │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --url                  <str>   Address of the gallery. Without it, that  │
│                                in the field gallery of the app.yaml, and │
│                                then http://127.0.0.1:8080. The login     │
│                                comes from the variables AG_UI_KIT_USER   │
│                                and AG_UI_KIT_PASSWORD, or from the same  │
│                                field.                                    │
│                                [env var: AG_UI_KIT_GALLERY_URL]          │
│ --wait    --no-wait    <bool>  Wait until the packages are installed.    │
│                                [default: wait]                           │
│ --help                 <bool>  Show this message and exit.               │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Upload a folder, and wait until its packages are installed

   $ ag-ui-kit apps upload my-app


   # Upload a zip file, and do not wait

   $ ag-ui-kit apps upload my-app.zip --no-wait
```

## ag-ui-kit apps delete

```text
Usage: ag-ui-kit apps delete [OPTIONS] {name}

 Delete the app NAME with its code, packages and conversations.

 Tables that the app made in a database stay.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    name      <str>  The app, as `ag-ui-kit apps list` names it.        │
│                       [required]                                         │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --url         <str>   Address of the gallery. A login comes from the     │
│                       variables AG_UI_KIT_USER and AG_UI_KIT_PASSWORD.   │
│                       [env var: AG_UI_KIT_GALLERY_URL]                   │
│                       [default: http://127.0.0.1:8080]                   │
│ --help        <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Delete the second upload of an app, by the name that the list shows

   $ ag-ui-kit apps delete my-app-2
```

## ag-ui-kit examples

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
