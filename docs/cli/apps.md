# ag-ui-kit apps

`ag-ui-kit apps` checks the folder of an app, and lists, uploads and deletes the apps of a running [gallery](../server/gallery.md):

```bash
ag-ui-kit apps check invoices
ag-ui-kit apps upload invoices
ag-ui-kit apps list
ag-ui-kit apps delete invoices
```

The gallery is at `http://127.0.0.1:8080` until `--url` or `AG_UI_KIT_GALLERY_URL` names another address. The login comes from `AG_UI_KIT_USER`, which is `user` by default, and `AG_UI_KIT_PASSWORD`. Only `check` and the upload of a folder need the extra `gallery`.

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
