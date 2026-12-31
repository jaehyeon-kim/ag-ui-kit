# ag-ui-kit apps

`ag-ui-kit apps` checks the folder of an app, and lists, uploads and deletes the apps of a running [gallery](https://jaehyeon.me/ag-ui-kit/latest/server/gallery/index.md):

```bash
ag-ui-kit apps check invoices
ag-ui-kit apps upload invoices
ag-ui-kit apps list
ag-ui-kit apps delete invoices
```

The gallery is at `http://127.0.0.1:8080` until `--url` or `AG_UI_KIT_GALLERY_URL` names another address. The login comes from `AG_UI_KIT_USER`, which is `user` by default, and `AG_UI_KIT_PASSWORD`. Only `check` and the upload of a folder need the extra `gallery`.

A command exits with 1 when the packages of an upload cannot be installed, and with 2 when the app is wrong or the gallery refuses.

______________________________________________________________________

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

______________________________________________________________________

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

______________________________________________________________________

## ag-ui-kit apps upload

```text
Usage: ag-ui-kit apps upload [OPTIONS] {app}

 Upload an APP to a gallery, which installs its packages.

 A folder is checked first, which needs the gallery extra. Files such
 as .env, .git and .venv are left out. A second upload of an app gets
 a name of its own, and the first one stays.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    app      <path>  The folder of the app, or a zip file of it.        │
│                       [required]                                         │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --url                  <str>   Address of the gallery. A login comes     │
│                                from the variables AG_UI_KIT_USER and     │
│                                AG_UI_KIT_PASSWORD.                       │
│                                [env var: AG_UI_KIT_GALLERY_URL]          │
│                                [default: http://127.0.0.1:8080]          │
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

______________________________________________________________________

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

______________________________________________________________________

## Help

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
