# Run in Docker

The image `ghcr.io/jaehyeon-kim/ag-ui-kit` serves the web chat for an AG-UI agent. Environment variables configure it, and it needs no Python code. The image runs on amd64 and arm64. The files of this page need Docker with Compose.

______________________________________________________________________

## Start the Chat

Save this file as `compose.yaml` in an empty folder. It starts two containers of the same image, the chat and an example agent:

```yaml
services:
  chat:
    image: ghcr.io/jaehyeon-kim/ag-ui-kit:0.5.0
    environment:
      AG_UI_KIT_AGENT: ${AG_UI_KIT_AGENT:-http://shop-assistant:8000/}
      AG_UI_KIT_TITLE: ${AG_UI_KIT_TITLE:-Shop Assistant}
      # Only this computer reaches the port below, so this chat has no login
      AG_UI_KIT_ALLOW_NO_LOGIN: "true"
    ports:
      - "127.0.0.1:8080:8080"
    volumes:
      - chats:/data
    # Gives the container the address of this computer on Linux too
    extra_hosts:
      - "host.docker.internal:host-gateway"

  shop-assistant:
    image: ghcr.io/jaehyeon-kim/ag-ui-kit:0.5.0
    command: shop-assistant
    environment:
      LLM_MODEL: ${LLM_MODEL:-}
      LLM_BASE_URL: ${LLM_BASE_URL:-http://host.docker.internal:11434/v1}
      OPENAI_API_KEY: ${OPENAI_API_KEY:-}
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY:-}
      GOOGLE_API_KEY: ${GOOGLE_API_KEY:-}
    extra_hosts:
      - "host.docker.internal:host-gateway"

volumes:
  chats:
```

The example agent needs a language model that can call tools. A file `.env` beside `compose.yaml` names the provider and the model. With [Ollama](https://ollama.com/) on the host, after `ollama pull qwen3.5:4b`:

```bash
LLM_MODEL=ollama:qwen3.5:4b
```

With a model in the cloud, the file also holds the key of the provider:

```bash
LLM_MODEL=anthropic:claude-sonnet-5-6
ANTHROPIC_API_KEY='the key'
```

| Variable                                                | Default            | What it is                                                                                                       |
| ------------------------------------------------------- | ------------------ | ---------------------------------------------------------------------------------------------------------------- |
| `LLM_MODEL`                                             | none               | the provider and the model, such as `openai:gpt-5.6-sol`. Without it, the agent answers which setting is missing |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY` | none               | the key of `openai:`, `anthropic:` or `google:`                                                                  |
| `LLM_BASE_URL`                                          | Ollama on the host | the address for `ollama:`, also of another server with the same API                                              |

Then start both containers, and open `http://127.0.0.1:8080`:

```bash
docker compose up --detach --wait
```

The agent lists orders, and asks before it cancels one:

On Linux, a container reaches Ollama only when it listens on more than `127.0.0.1`. Start it with `OLLAMA_HOST=0.0.0.0:11434`, and keep other computers out with a firewall.

______________________________________________________________________

## Connect to an Agent

`AG_UI_KIT_AGENT` holds the address of the AG-UI endpoint. Inside the container, `localhost` is the container itself, so use one of these addresses in `.env`:

| Where the agent runs                  | Address                                               |
| ------------------------------------- | ----------------------------------------------------- |
| in a service of the same Compose file | `http://my-agent:8000/`, with the name of the service |
| on the host                           | `http://host.docker.internal:8000/`                   |

On Linux, a container cannot reach a program that listens on `127.0.0.1` of the host. Let the agent listen on the address of the Docker bridge, which is `172.17.0.1` by default. Docker Desktop needs no change.

`AG_UI_KIT_HEADERS` holds headers for every request to the agent, one `Name: value` in a line. Save this file as `headers.yaml` beside `compose.yaml` to send a token:

```yaml
services:
  chat:
    environment:
      AG_UI_KIT_HEADERS: |
        Authorization: Bearer ${AGENT_TOKEN:?is not set}
        X-Client: ag-ui-kit
```

Then write the token into `.env`, and name both files there, so that Compose reads them together:

```bash
COMPOSE_PATH_SEPARATOR=,
COMPOSE_FILE=compose.yaml,headers.yaml
AGENT_TOKEN='the token'
```

Keep the single quotes around a token or a password. Without them, Compose takes `$` for the start of a variable, and a space with `#` for the start of a comment.

- **All users:** the headers are the same for every user of the chat.
- **Secrets:** no page, error or log of the chat shows a token or a password among the headers. That is the value of a name such as `Authorization`, `Cookie` or `X-Api-Key`, and a value that looks as if a program made it. The chat also hides one that the agent repeats in an error, but it does not change the answers of the agent.
- **`docker inspect`** shows the variables of a container. To keep a token out of them, put the lines into a file, give it to the container as a secret as [`users.yaml`](#ask-for-a-login) does with `users.txt`, and set `AG_UI_KIT_HEADERS_FILE` to `/run/secrets/` and its name.
- **Network:** `http://` sends the token in plain text. Use `https://` for an agent on another computer.

The chat starts without the agent. A message then gets the error "cannot reach the agent", with the button **Try again**.

Results of tools appear as text, and approvals with their arguments. Cards need [a program in Python](https://jaehyeon.me/ag-ui-kit/latest/guides/cards-and-widgets/index.md).

______________________________________________________________________

## Ask for a Login

Inside a container, the chat listens on an address that others can reach. It refuses to start there without a login, unless `AG_UI_KIT_ALLOW_NO_LOGIN` is `true`. The image never sets this variable. `compose.yaml` does, because it publishes the port on `127.0.0.1`, where only the host reaches it. The other containers of the file can open the chat too.

| Login           | Variables                              | Suits                                                   |
| --------------- | -------------------------------------- | ------------------------------------------------------- |
| one user        | `AG_UI_KIT_USER`, `AG_UI_KIT_PASSWORD` | one person, or a shared account                         |
| a file of users | `AG_UI_KIT_USERS`                      | a few people                                            |
| a proxy         | `AG_UI_KIT_USER_HEADER`                | an existing login, as [Login Proxy](#login-proxy) shows |

**One user:** the name and the password are variables. Save this file as `login.yaml` beside `compose.yaml`:

```yaml
services:
  chat:
    environment:
      AG_UI_KIT_ALLOW_NO_LOGIN: "false"
      AG_UI_KIT_USER: ann
      AG_UI_KIT_PASSWORD: ${AG_UI_KIT_PASSWORD:?is not set}
```

Name it in `.env`, and write the password there. Leave out `headers.yaml` when the agent needs no token:

```bash
COMPOSE_PATH_SEPARATOR=,
COMPOSE_FILE=compose.yaml,headers.yaml,login.yaml
AG_UI_KIT_PASSWORD='the password'
```

**Several users:** write a file `users.txt` with a line `name:password` for each. The user 1000 of the container has to be able to read it. Save this file as `users.yaml`, and name it in `COMPOSE_FILE` in place of `login.yaml`:

```yaml
services:
  chat:
    environment:
      AG_UI_KIT_ALLOW_NO_LOGIN: "false"
      AG_UI_KIT_USERS: /run/secrets/users
    secrets:
      - users

secrets:
  users:
    file: users.txt
```

- **Conversations:** each user sees only their own. Those from before the login stay in the file, but no user sees them.
- **End of a login:** after seven days, when the user presses **Log out**, or when the container starts again.
- **Wrong passwords:** after ten from one address within a minute, the chat takes no more from there for up to a minute.

### HTTPS

The chat speaks HTTP, so a password would cross a network in plain text. Put a proxy with HTTPS in front of it, on the same computer or as a service of the Compose file. The proxy has to pass on websockets and the header `Host`, and to set `X-Forwarded-Proto` and `X-Forwarded-For`.

The chat believes the last two only from the addresses in `FORWARDED_ALLOW_IPS`. With them, a browser sends its login only over HTTPS, and wrong passwords count for each visitor and not for the proxy. Save this file as `proxy.yaml`, and add it to `COMPOSE_FILE`. It gives the network of the containers a fixed range, and trusts that range:

```yaml
services:
  chat:
    environment:
      # Whose X-Forwarded-Proto and X-Forwarded-For the chat believes
      FORWARDED_ALLOW_IPS: 172.30.0.0/24

networks:
  default:
    ipam:
      config:
        - subnet: 172.30.0.0/24
```

When another network of the host has this range, choose another one, and write it in both places. Remove running containers first with `docker compose down`, because the network changes. **Do not set `*`.** Every visitor could then claim to be another one.

______________________________________________________________________

## Login Proxy

A login proxy checks who the user is, and names them in a header of each request that it passes on. `AG_UI_KIT_USER_HEADER` holds the name of that header. The chat then has no login page and no **Log out** button, and each user sees only their own conversations.

This example uses [Caddy](https://caddyserver.com/docs/caddyfile/directives/basic_auth) with a password and HTTPS. Save this file as `Caddyfile` beside `compose.yaml`:

```caddyfile
# The browser reaches the chat at this name, over HTTPS
localhost {
    basic_auth {
        ann {$PASSWORD_HASH}
    }
    reverse_proxy chat:8080 {
        # Replaces a header of this name that a visitor sends
        header_up X-Forwarded-User {http.auth.user.id}
    }
}
```

Save this file as `login-proxy.yaml`. It replaces `login.yaml` and `proxy.yaml`:

```yaml
services:
  chat:
    environment:
      AG_UI_KIT_ALLOW_NO_LOGIN: "false"
      # The header in which the proxy names the user
      AG_UI_KIT_USER_HEADER: X-Forwarded-User
      # The only address whose header the chat believes, which is that of the proxy
      FORWARDED_ALLOW_IPS: 172.30.0.2
    # Only the proxy reaches the chat
    ports: !reset []

  proxy:
    image: caddy:2
    environment:
      PASSWORD_HASH: ${PASSWORD_HASH:?is not set}
    ports:
      - "443:443"
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile:ro
      - certificates:/data
    networks:
      default:
        ipv4_address: 172.30.0.2

networks:
  default:
    ipam:
      config:
        - subnet: 172.30.0.0/24
          # The other containers take their addresses from here, so that of the proxy stays free
          ip_range: 172.30.0.128/25

volumes:
  certificates:
```

Caddy keeps a hash of the password. This command asks for the password and prints the hash:

```bash
docker run --rm -it caddy:2 caddy hash-password
```

Write the hash into `.env` in single quotes, because it holds `$`, and name the file:

```bash
COMPOSE_PATH_SEPARATOR=,
COMPOSE_FILE=compose.yaml,login-proxy.yaml
PASSWORD_HASH='the hash'
```

After `docker compose up --detach --wait`, the chat is at `https://localhost`. Caddy signs the certificate for `localhost` itself, so the browser warns about it. With a public domain name in its place in the `Caddyfile`, Caddy [gets a public certificate](https://caddyserver.com/docs/automatic-https). The name has to point to the computer, ports 80 and 443 have to be open from outside, and `login-proxy.yaml` has to publish port 80 too.

The chat takes the header only from the addresses in `FORWARDED_ALLOW_IPS`:

| Request                                                | Answer          |
| ------------------------------------------------------ | --------------- |
| from another address                                   | 403             |
| from the proxy, without the header or with two of them | 401             |
| to `/health`                                           | always answered |

- **Address of the proxy:** the variable is needed, and names only the proxy. The chat does not start with an empty value, `*`, `0.0.0.0/0` or a name.
- **Header of a visitor:** the proxy has to replace a header of this name that comes from outside, as `header_up` does here.
- **Other logins:** the variable cannot stand beside `AG_UI_KIT_USER`, `AG_UI_KIT_USERS` or `AG_UI_KIT_PASSWORD`.
- **Removed users:** an open page keeps its connection for up to seven days. Start the container again to close it at once.

______________________________________________________________________

## Settings

The image starts [`ag-ui-kit serve`](https://jaehyeon.me/ag-ui-kit/latest/cli/index.md). Each of its options has a variable:

| Variable                   | What it sets                                                                                           | In the image             |
| -------------------------- | ------------------------------------------------------------------------------------------------------ | ------------------------ |
| `AG_UI_KIT_AGENT`          | address of the agent                                                                                   | none, it is needed       |
| `AG_UI_KIT_HEADERS`        | headers for the agent, one `Name: value` in a line                                                     | none                     |
| `AG_UI_KIT_HEADERS_FILE`   | file with the same lines                                                                               | none                     |
| `AG_UI_KIT_TITLE`          | title of the chat                                                                                      | `Chat`                   |
| `AG_UI_KIT_LOGO`           | file or web address of a picture before the title                                                      | none                     |
| `AG_UI_KIT_COLORS`         | colours by role, such as `primary=#0f766e,quiet=#eef6f5`                                               | those of ag-ui-kit       |
| `AG_UI_KIT_DARK_COLORS`    | the same for the dark mode                                                                             | those of ag-ui-kit       |
| `AG_UI_KIT_MODE`           | `light`, `dark`, or `system` for that of the browser with a button to change it                        | `system`                 |
| `AG_UI_KIT_USER`           | name for one login                                                                                     | `user`                   |
| `AG_UI_KIT_PASSWORD`       | password for one login                                                                                 | none                     |
| `AG_UI_KIT_USERS`          | file with several logins                                                                               | none                     |
| `AG_UI_KIT_USER_HEADER`    | header in which a [login proxy](#login-proxy) names the user                                           | none                     |
| `FORWARDED_ALLOW_IPS`      | addresses of the proxy whose headers the chat believes, needed with `AG_UI_KIT_USER_HEADER`            | none                     |
| `AG_UI_KIT_ALLOW_NO_LOGIN` | `true` for a chat without a login                                                                      | `false`                  |
| `AG_UI_KIT_CONVERSATIONS`  | file with the conversations                                                                            | `/data/conversations.db` |
| `AG_UI_KIT_KEEP_DAYS`      | days without a change after which a conversation is deleted, also a pinned one                         | none, so all stay        |
| `AG_UI_KIT_KEEP_RUNNING`   | seconds that the agent works on when no page shows its conversation. `0` ends a run with its page      | `3600`                   |
| `AG_UI_KIT_TIMES`          | `true` to show when each message was written                                                           | `false`                  |
| `AG_UI_KIT_NOTICES`        | `false` for a chat without [notices](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#notices) | `true`                   |
| `AG_UI_KIT_HOST`           | address to listen on                                                                                   | `0.0.0.0`                |
| `AG_UI_KIT_PORT`           | port to listen on                                                                                      | `8080`                   |

[`web.Colors`](https://jaehyeon.me/ag-ui-kit/latest/api/#ag_ui_kit.web.Colors) lists the roles of the colours. A logo from a file needs a volume that puts it into the container.

`/health` answers without a login and says only that the chat runs. Docker uses it to tell whether the container is healthy.

The image holds the package latex2mathml, which draws formulas, with its MIT licence in `/usr/share/doc/ag-ui-kit/LICENSES.md`. It does not hold textual-image, because it has no terminal chat.

______________________________________________________________________

## Keep and Remove Conversations

The volume `chats` keeps the conversations when the containers are replaced, for example for a new version. Once a new version has opened the file, an older one cannot open it any more.

These commands write each conversation as a Markdown file into the folder `saved` of the volume, and copy the folder to the host:

```bash
docker compose exec chat ag-ui-kit export /data/conversations.db --output /data/saved
docker compose cp chat:/data/saved saved
```

`docker compose down` removes the containers, and `--volumes` the conversations too:

```bash
docker compose down
docker compose down --volumes
```

______________________________________________________________________

## Serve Without Docker

`ag-ui-kit serve` starts the same chat from a shell, with the extra `web`:

```bash
ag-ui-kit serve http://127.0.0.1:8000/ --title "Shop Assistant" --conversations chats.db
```

- **Login:** on `127.0.0.1` it needs none, and then answers only to the names of this computer, such as `localhost`.
- **Conversations:** it keeps them only when `--conversations` names a file.
- **Secrets:** no option takes a password or a header, because other users of the computer can see the options of a program. Set `AG_UI_KIT_PASSWORD` or `AG_UI_KIT_HEADERS`, or name a file with `--users` or `--headers-file`.

______________________________________________________________________

## Runnable Example

The folder [`docs/snippets/run-in-docker`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/v0.5.0/docs/snippets/run-in-docker) holds the files of this page:

| File                                                                                                                                                                                                                                 | What it adds                    |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------- |
| [`compose.yaml`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/run-in-docker/compose.yaml)                                                                                                                     | the chat and the example agent  |
| [`headers.yaml`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/run-in-docker/headers.yaml)                                                                                                                     | the token of an agent           |
| [`login.yaml`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/run-in-docker/login.yaml), [`users.yaml`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/run-in-docker/users.yaml)           | a login for one user or several |
| [`proxy.yaml`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/run-in-docker/proxy.yaml)                                                                                                                         | the trust in a proxy with HTTPS |
| [`login-proxy.yaml`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/run-in-docker/login-proxy.yaml), [`Caddyfile`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/run-in-docker/Caddyfile) | a proxy that asks for the login |
