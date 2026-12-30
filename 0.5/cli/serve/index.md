# ag-ui-kit serve

`ag-ui-kit serve` serves a chat as a web page, for the agent at an AG-UI address. It needs the extra `web`:

```bash
ag-ui-kit serve http://127.0.0.1:8000/ --title "Shop Assistant" --conversations chats.db
```

The page is at `http://127.0.0.1:8080`, and Ctrl+C ends the server. [Server](https://jaehyeon.me/ag-ui-kit/latest/server/index.md) describes the login, the conversations and the Docker image, which runs the same command. [Settings](https://jaehyeon.me/ag-ui-kit/latest/server/settings/index.md) lists the variables that take the place of the options.

______________________________________________________________________

## Help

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
