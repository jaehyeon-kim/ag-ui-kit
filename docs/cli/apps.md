# ag-ui-kit apps

`ag-ui-kit apps` checks the folder of an app, and lists, uploads and deletes the apps of a running [gallery](../server/gallery.md):

```bash
ag-ui-kit apps check invoices
ag-ui-kit apps upload invoices
ag-ui-kit apps list
ag-ui-kit apps delete invoices
```

`check` and the upload of a folder need the extra `gallery`. The commands find the gallery and its login in this order:

| | Address | Login |
|---|---|---|
| 1 | `--url`, or the variable `AG_UI_KIT_GALLERY_URL` | the variables `AG_UI_KIT_USER`, which is `user` by default, and `AG_UI_KIT_PASSWORD` |
| 2 | for `upload` of a folder, `url` in the field `gallery` of its `app.yaml` | `user` and `password` in the same field |
| 3 | `http://127.0.0.1:8080` | none |

[Upload and Delete](../server/gallery.md#upload-and-delete) shows the file. The field `gallery` is not uploaded.

A command exits with 1 when the packages of an upload cannot be installed, and with 2 when the app is wrong or the gallery refuses.

---

## ag-ui-kit apps check

<!-- help: ag-ui-kit apps check -->

---

## ag-ui-kit apps list

<!-- help: ag-ui-kit apps list -->

---

## ag-ui-kit apps upload

<!-- help: ag-ui-kit apps upload -->

---

## ag-ui-kit apps delete

<!-- help: ag-ui-kit apps delete -->

---

## Help

<!-- help: ag-ui-kit apps -->
