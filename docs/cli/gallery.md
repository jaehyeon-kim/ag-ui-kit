# ag-ui-kit gallery

`ag-ui-kit gallery` serves a page that lists apps, and runs the ones that users open. It needs the extra `gallery`:

```bash
ag-ui-kit gallery --title "Apps of the Shop"
```

The page is at `http://127.0.0.1:8080`, and Ctrl+C ends the gallery with every app that it started. The title, the users and the minutes until an unused app stops can also be in a file:

```bash
ag-ui-kit gallery --config gallery.yaml
```

[Settings](../server/settings.md#gallery) shows this file, and lists the variables that take the place of the options. An option or a variable comes before the file. [Gallery](../server/gallery.md) describes the format of an app, the models and the uploads.

---

## Help

<!-- help: ag-ui-kit gallery -->
