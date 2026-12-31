# Docker

The image `ghcr.io/jaehyeon-kim/ag-ui-kit` runs [`ag-ui-kit serve`](https://jaehyeon.me/ag-ui-kit/latest/server/index.md), the web chat for an AG-UI agent. With the command `ag-ui-kit gallery`, it runs the [gallery](https://jaehyeon.me/ag-ui-kit/latest/server/gallery/index.md) with the three examples. Environment variables configure it. It runs on amd64 and arm64. The files of this page need Docker with Compose.

______________________________________________________________________

## Start the Chat

Save this file as `compose.yaml` in an empty folder. It starts two containers of the same image, the chat and an example agent:

```yaml
services:
  chat:
    image: ghcr.io/jaehyeon-kim/ag-ui-kit:0.6.0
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
    image: ghcr.io/jaehyeon-kim/ag-ui-kit:0.6.0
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
- **`docker inspect`** shows the variables of a container. To keep a token out of them, put the lines into a file, give it to the container as a secret as [`users.yaml`](https://jaehyeon.me/ag-ui-kit/latest/server/login-and-https/#file-of-users) does with `users.txt`, and set `AG_UI_KIT_HEADERS_FILE` to `/run/secrets/` and its name.
- **Network:** `http://` sends the token in plain text. Use `https://` for an agent on another computer.

[Settings](https://jaehyeon.me/ag-ui-kit/latest/server/settings/index.md) lists the other variables, and [Login and HTTPS](https://jaehyeon.me/ag-ui-kit/latest/server/login-and-https/index.md) opens the chat to other people.

______________________________________________________________________

## Full Files

compose.yaml

```yaml
services:
  chat:
    image: ghcr.io/jaehyeon-kim/ag-ui-kit:0.6.0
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
    image: ghcr.io/jaehyeon-kim/ag-ui-kit:0.6.0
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

headers.yaml

```yaml
services:
  chat:
    environment:
      AG_UI_KIT_HEADERS: |
        Authorization: Bearer ${AGENT_TOKEN:?is not set}
        X-Client: ag-ui-kit
```
