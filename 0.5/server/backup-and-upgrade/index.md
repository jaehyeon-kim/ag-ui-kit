# Backup and Upgrade

The server keeps all of its data in one SQLite file, which holds the conversations of all users. The [Compose file](https://jaehyeon.me/ag-ui-kit/latest/server/docker/#start-the-chat) puts it at `/data/conversations.db` in the volume `chats`, which stays when the containers are replaced.

______________________________________________________________________

## Export Conversations

These commands write each conversation as a Markdown file into the folder `saved` of the volume, and copy the folder to the host:

```bash
docker compose exec chat ag-ui-kit export /data/conversations.db --output /data/saved
docker compose cp chat:/data/saved saved
```

[`ag-ui-kit export`](https://jaehyeon.me/ag-ui-kit/latest/cli/export/index.md) can also write JSON, or the conversations of one user.

______________________________________________________________________

## Back Up the File

A copy of the file restores the chat with all conversations. Stop the chat first, so that the copy is complete:

```bash
docker compose stop chat
docker compose cp chat:/data/. backup
docker compose start chat
```

To restore it, copy the folder back. The copy belongs to `root`, so the third command gives it to the user of the chat:

```bash
docker compose stop chat
docker compose cp backup/. chat:/data
docker compose run --rm --no-deps --user root --entrypoint chown chat -R 1000:1000 /data
docker compose start chat
```

______________________________________________________________________

## Remove Conversations

- **By a user:** the list beside the chat has a menu that deletes a conversation.
- **By age:** `AG_UI_KIT_KEEP_DAYS` deletes each conversation that did not change for so many days, also a pinned one.
- **All of them:** `docker compose down` removes the containers, and `--volumes` the conversations too:

```bash
docker compose down
docker compose down --volumes
```

______________________________________________________________________

## Upgrade

Write the new version into the two lines `image:` of `compose.yaml`, and start the containers again:

```bash
docker compose up --detach --wait
```

The chat brings the file of an older version up to date when it opens it. After that, an older version cannot open the file any more, so [back up the file](#back-up-the-file) first. The [changelog](https://jaehyeon.me/ag-ui-kit/latest/about/changelog/index.md) lists what a version changes. Users have to log in again.

______________________________________________________________________

## Health Check

`/health` answers without a login, and says only that the chat runs. It does not ask the agent. Docker uses it to tell whether the container is healthy, and `docker compose ps` shows the result. A monitor can read the same address:

```bash
curl http://127.0.0.1:8080/health
```
