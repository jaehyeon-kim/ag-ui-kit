# ag-ui-kit gallery

`ag-ui-kit gallery` serves a page that lists apps, and runs the ones that users open. It needs the extra `gallery`:

```bash
ag-ui-kit gallery --title "Apps of the Shop"
```

The page is at `http://127.0.0.1:8080`, and Ctrl+C ends the gallery with every app that it started. [Gallery](https://jaehyeon.me/ag-ui-kit/latest/server/gallery/index.md) describes the format of an app, the models and the uploads. [Settings](https://jaehyeon.me/ag-ui-kit/latest/server/settings/index.md) lists the variables that take the place of the options.

______________________________________________________________________

## Help

```text
Usage: ag-ui-kit gallery [OPTIONS]

 Serve a page that lists apps, and runs the ones that users open.

 An app is a folder with an agent, a chat, a requirements.txt and an
 app.yaml. Users upload it as a zip file, and it runs on this computer
 with packages of its own. Give a login only to people who may run
 programs here. Needs the gallery extra.

╭─ Options ────────────────────────────────────────────────────────────────╮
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
```
