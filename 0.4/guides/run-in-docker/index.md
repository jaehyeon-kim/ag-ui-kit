# Run in Docker

The image `ghcr.io/jaehyeon-kim/ag-ui-kit` holds a web chat that starts from settings alone, without a line of Python. This guide starts it beside the Shop Assistant, connects it to an agent of yours, and gives it a login. You need Docker with Compose. The image runs on amd64 and arm64.

## Start the Chat

Save this file as `compose.yaml` in an empty folder. It starts two containers of the same image, the chat and an example agent:

```yaml
services:
  chat:
    image: ghcr.io/jaehyeon-kim/ag-ui-kit:0.4.0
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
    image: ghcr.io/jaehyeon-kim/ag-ui-kit:0.4.0
    command: shop-assistant
    environment:
      LLM_MODEL: ${LLM_MODEL:-}
      LLM_BASE_URL: ${LLM_BASE_URL:-http://host.docker.internal:11434/v1}
    extra_hosts:
      - "host.docker.internal:host-gateway"

volumes:
  chats:
```

The example agent needs a language model that can call tools. `LLM_MODEL` names it, and `LLM_BASE_URL` is a server with the API of OpenAI. Without `LLM_BASE_URL`, that is [Ollama](https://ollama.com/) on your computer. On Linux, Ollama has to listen on more than `127.0.0.1` for a container to reach it: start it with `OLLAMA_HOST=0.0.0.0:11434`, and keep other computers out with a firewall. Put the name of a model that Ollama has into a file `.env` beside `compose.yaml`:

```bash
LLM_MODEL=qwen3:4b
```

Then start both, and open `http://127.0.0.1:8080`:

```bash
docker compose up --detach --wait
```

Send "Which orders are late? Cancel order 1042.". The agent asks before it cancels the order:

Without `LLM_MODEL`, the chat works too, and the agent answers which setting is missing.

## Connect Your Own Agent

`AG_UI_KIT_AGENT` holds the address of the agent's AG-UI endpoint. The name `localhost` stands for the container itself, so use one of these addresses in `.env`:

| Where the agent runs                  | Address                                               |
| ------------------------------------- | ----------------------------------------------------- |
| in a service of the same Compose file | `http://my-agent:8000/`, with the name of the service |
| on your computer                      | `http://host.docker.internal:8000/`                   |

On Linux, a program on your computer that listens on `127.0.0.1` cannot be reached from a container. Let the agent listen on the address of the Docker bridge, which is `172.17.0.1` unless you changed it. Docker Desktop needs no change.

When the agent needs a token, `AG_UI_KIT_HEADERS` holds the headers of every request to it, one `Name: value` in a line. Save this file as `headers.yaml` beside `compose.yaml`:

```yaml
services:
  chat:
    environment:
      AG_UI_KIT_HEADERS: |
        Authorization: Bearer ${AGENT_TOKEN:?is not set}
        X-Client: ag-ui-kit
```

Then put the token into `.env`, and name both files there, so that Compose reads them together:

```bash
COMPOSE_PATH_SEPARATOR=,
COMPOSE_FILE=compose.yaml,headers.yaml
AGENT_TOKEN='your token'
```

Keep the single quotes around a token or a password. Without them, Compose takes `$` for the start of a variable, and a space with `#` for the start of a comment.

`docker inspect` shows the variables of a container. To keep a token out of them, put the same lines into a file, give it to the container as a secret as [Ask for a Login](#ask-for-a-login) does with `users.txt`, and set `AG_UI_KIT_HEADERS_FILE` to `/run/secrets/` and its name.

The headers are the same for every user of the chat. No page, error or log of the chat shows a token or a password among them, and the chat hides one that the agent repeats in an error. That is the value of a name such as `Authorization`, `Cookie` or `X-Api-Key`, and a value that looks as if a program made it. An error names the address of the agent without its query. The chat does not change the answers of the agent. Use an address with `https://` for an agent on another computer, because `http://` sends the token in plain text.

The chat starts without the agent. A message then gets the answer "cannot reach the agent", with the button **Try again**, which works as soon as the agent runs.

The chat shows results as text, and approvals with their arguments. Cards of your own need [a few lines of Python](https://jaehyeon.me/ag-ui-kit/latest/guides/cards-and-widgets/index.md).

## Ask for a Login

Inside a container, the chat has to listen on an address that others can reach. So it refuses to start without a login, unless `AG_UI_KIT_ALLOW_NO_LOGIN` says that this is what you want. The image never sets it. The first file of this page does, because its port is published on `127.0.0.1`, where only your computer reaches it. The other containers of the file can also open the chat.

Before you publish the port for others, set a login. Save this file as `login.yaml` beside `compose.yaml`:

```yaml
services:
  chat:
    environment:
      AG_UI_KIT_ALLOW_NO_LOGIN: "false"
      AG_UI_KIT_USER: ann
      AG_UI_KIT_PASSWORD: ${AG_UI_KIT_PASSWORD:?is not set}
```

Name it in `.env` too, and put the password there. Leave out `headers.yaml` when your agent needs no token:

```bash
COMPOSE_PATH_SEPARATOR=,
COMPOSE_FILE=compose.yaml,headers.yaml,login.yaml
AG_UI_KIT_PASSWORD='your password'
```

For several people, write a file `users.txt` with a line `name:password` for each. Save this file as `users.yaml`, and name it in `COMPOSE_FILE` in place of `login.yaml`. It gives `users.txt` to the container as a secret:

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

The user 1000 of the container has to be able to read the file. Each user sees only their own conversations. Conversations from before the login stay in the file, but no user sees them. A login lasts seven days, until the user presses **Log out**, or until the container starts again. After ten wrong passwords from one address within a minute, the chat takes no more from there for up to a minute.

The chat speaks HTTP, so a password would cross a network in plain text. Put a proxy with HTTPS in front of it, on the same computer or as a service of the same Compose file. The proxy has to pass on websockets and the header `Host`, and to set `X-Forwarded-Proto` and `X-Forwarded-For`.

The chat believes the last two only from the addresses in the variable `FORWARDED_ALLOW_IPS`. With them, a browser sends its login only over HTTPS, and wrong passwords count for each visitor and not for the proxy. Save this file as `proxy.yaml`, and add it to `COMPOSE_FILE`. It gives the network of the containers a fixed range, and names that range:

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

When another network on your computer has this range already, choose another one, and write it in both places. Containers that run already have to go first, with `docker compose down`, because the network changes. Do not set `*`, because then every visitor could claim to be another one.

## Settings

The image starts [`ag-ui-kit serve`](https://jaehyeon.me/ag-ui-kit/latest/cli/index.md). Each of its options has a variable:

| Variable                   | What it sets                                             | In the image             |
| -------------------------- | -------------------------------------------------------- | ------------------------ |
| `AG_UI_KIT_AGENT`          | address of the agent                                     | none, it is needed       |
| `AG_UI_KIT_HEADERS`        | headers for the agent, one `Name: value` in a line       | none                     |
| `AG_UI_KIT_HEADERS_FILE`   | file with the same lines                                 | none                     |
| `AG_UI_KIT_TITLE`          | title of the chat                                        | `Chat`                   |
| `AG_UI_KIT_LOGO`           | file or web address of a picture before the title        | none                     |
| `AG_UI_KIT_COLORS`         | colours by role, such as `primary=#0f766e,quiet=#eef6f5` | those of ag-ui-kit       |
| `AG_UI_KIT_DARK_COLORS`    | the same for the dark mode                               | those of ag-ui-kit       |
| `AG_UI_KIT_MODE`           | `light`, `dark`, or `system` for that of the browser     | `system`                 |
| `AG_UI_KIT_USER`           | name for one login                                       | `user`                   |
| `AG_UI_KIT_PASSWORD`       | password for one login                                   | none                     |
| `AG_UI_KIT_USERS`          | file with several logins                                 | none                     |
| `AG_UI_KIT_ALLOW_NO_LOGIN` | `true` for a chat without a login                        | `false`                  |
| `AG_UI_KIT_CONVERSATIONS`  | file with the conversations                              | `/data/conversations.db` |
| `AG_UI_KIT_HOST`           | address to listen on                                     | `0.0.0.0`                |
| `AG_UI_KIT_PORT`           | port to listen on                                        | `8080`                   |

[`web.Colors`](https://jaehyeon.me/ag-ui-kit/latest/api/#ag_ui_kit.web.Colors) lists the roles of the colours. A logo from a file needs a volume that puts it into the container.

The image holds the package latex2mathml, which draws formulas, with its MIT licence in `/usr/share/doc/ag-ui-kit/LICENSES.md`. It does not hold textual-image, because it has no terminal chat.

`/health` answers without a login and says only that the chat runs. Docker asks it to tell whether the container is healthy.

## Keep and Remove Conversations

The volume `chats` keeps the conversations when you replace the containers, for example for a new version. This removes the containers, and with `--volumes` the conversations too:

```bash
docker compose down
docker compose down --volumes
```

## Serve Without Docker

The same chat starts from a shell, with the extra `web`. On `127.0.0.1` it needs no login, and then answers only to the names of this computer, such as `localhost`. It keeps conversations only when you name a file:

```bash
ag-ui-kit serve http://127.0.0.1:8000/ --title "Shop Assistant" --conversations chats.db
```

There is no option for the password or a header, because other users of the computer can see the options of a program. Set the variable `AG_UI_KIT_PASSWORD`, or name a file with `--users`. For the headers, set `AG_UI_KIT_HEADERS`, or name a file with `--headers-file`.

## Runnable Example

[`docs/snippets/run-in-docker/compose.yaml`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/run-in-docker/compose.yaml) is the first file of this page. [`login.yaml`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/run-in-docker/login.yaml) and [`users.yaml`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/run-in-docker/users.yaml) add a login, [`headers.yaml`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/run-in-docker/headers.yaml) adds the token of an agent, and [`proxy.yaml`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/run-in-docker/proxy.yaml) trusts a proxy.
