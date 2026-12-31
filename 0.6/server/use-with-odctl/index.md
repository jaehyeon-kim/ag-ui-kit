# Use with odctl

[odctl](https://jaehyeon.me/odctl/) starts groups of services with Docker Compose. Its profile `ag-ui-kit` runs the web chat with a login, and an example agent that answers questions about the orders of a shop. [Services and Chat Server](https://jaehyeon.me/ag-ui-kit/latest/get-started/services-and-chat-server/#install-odctl) installs odctl.

______________________________________________________________________

## Start the Chat

One command starts it:

```bash
odctl up ag-ui-kit
```

Open `http://127.0.0.1:8091`, and log in as `user` with the password `password`. The profile starts two containers of the [image](https://jaehyeon.me/ag-ui-kit/latest/server/docker/index.md):

| Container        | What it is        | Address on the host     | Address in the network `odctl` |
| ---------------- | ----------------- | ----------------------- | ------------------------------ |
| `ag-ui-kit`      | the chat          | `http://127.0.0.1:8091` | `http://ag-ui-kit:8080`        |
| `shop-assistant` | the example agent | none                    | `http://shop-assistant:8000/`  |

______________________________________________________________________

## Set the Model

The example agent has no model at first, and answers which setting is missing. `odctl init` copies the files of odctl to the folder `.odctl`, where `LLM_MODEL` in the file `.env` names the model. Run `odctl init` once, and every later command in the same folder. With [Ollama](https://ollama.com/) on the host, after `ollama pull qwen3.5:4b`:

```bash
odctl init
sed -i.bak 's|^LLM_MODEL=.*|LLM_MODEL="qwen3.5:4b"|' .odctl/.env
odctl recreate ag-ui-kit
```

- **Other profiles:** Airflow, Spark, Flink, Trino, MLflow and Langfuse of odctl get the same variable, and they expect the name of the model alone. The example agent takes a name without a provider as a model of Ollama.
- **Another server:** `LLM_BASE_URL` in the same file is the address of a server with the same API, as the container reaches it. Without it, the address is that of Ollama on the host.
- **Model in the cloud:** the profile passes on no key. Add the key to `environment` of the service `shop-assistant` in `.odctl/compose-aieng.yml`, such as `ANTHROPIC_API_KEY`, and set `LLM_MODEL` there to a name with the provider, such as `anthropic:claude-sonnet-5-6`.
- **Linux:** set `ODCTL_HOST_GATEWAY="true"` in `.odctl/.env`, so that a container finds the host. Ollama has to [listen on more than `127.0.0.1`](https://jaehyeon.me/ag-ui-kit/latest/server/docker/#start-the-chat).

______________________________________________________________________

## Connect to an Agent

`AG_UI_KIT_AGENT` in `.odctl/.env` holds the address of the agent, as the container of the chat reaches it:

| Where the agent runs                  | Address                                                 |
| ------------------------------------- | ------------------------------------------------------- |
| on the host                           | `http://host.docker.internal:8000/`                     |
| in a container of the network `odctl` | `http://my-agent:8000/`, with the name of the container |

These commands connect the chat to an agent on the host:

```bash
sed -i.bak 's|^AG_UI_KIT_AGENT=.*|AG_UI_KIT_AGENT="http://host.docker.internal:8000/"|' .odctl/.env
odctl recreate ag-ui-kit
```

[Connect to an Agent](https://jaehyeon.me/ag-ui-kit/latest/server/docker/#connect-to-an-agent) describes on which address an agent on Linux has to listen. A container of another Compose file joins the network `odctl` as an external network.

______________________________________________________________________

## Let the Agent Read Services

An agent can work with the data of the services that odctl starts. Start their profile beside the chat, such as PostgreSQL:

```bash
odctl up postgres
```

| Service              | Profile      | From the host           | In the network `odctl` |
| -------------------- | ------------ | ----------------------- | ---------------------- |
| PostgreSQL           | `postgres`   | `127.0.0.1:5432`        | `postgres:5432`        |
| Kafka                | `kafka-lite` | `127.0.0.1:9092`        | `broker-1:19092`       |
| Iceberg REST catalog | `catalog`    | `http://127.0.0.1:8181` | `http://catalog:8181`  |
| Valkey               | `valkey`     | `127.0.0.1:6379`        | `valkey:6379`          |

PostgreSQL has the database `odctl` and the login `user` with the password `password`. The tools of the agent open these addresses, and the chat needs no change. The [examples](https://jaehyeon.me/ag-ui-kit/latest/examples/index.md) have such agents, which read a PostgreSQL of odctl.

______________________________________________________________________

## Change Other Settings

Every variable under [Settings](https://jaehyeon.me/ag-ui-kit/latest/server/settings/index.md) also works here. Add it to `environment` of the service `ag-ui-kit` in `.odctl/compose-aieng.yml`, and run `odctl recreate ag-ui-kit`.

`AG_UI_KIT_VERSION` in `.odctl/.env` fixes the version of the image. When it is empty, each `odctl up` takes the newest release.

______________________________________________________________________

## Stop the Chat

The conversations are in the volume `ag-ui-kit-data`. The first command keeps it, and the second one removes it too:

```bash
odctl down ag-ui-kit
odctl down ag-ui-kit --volumes
```

[Agent Chat](https://jaehyeon.me/odctl/latest/guides/ag-ui-kit/) in the docs of odctl describes the profile from the side of odctl.
