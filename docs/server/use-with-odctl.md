# Use with odctl

[odctl](https://jaehyeon.me/odctl/) starts groups of services with Docker Compose. Its profile `ag-ui-kit` runs the [gallery](gallery.md), a page that lists apps with their agents and opens them. The profile `desflow-lite` runs the services that the three examples read.

---

<a id="start-the-chat"></a>

## Start the Gallery

This needs Docker, and odctl 1.17.0 or later. [Install odctl](../get-started/services-and-chat-server.md#install-odctl) describes the installation:

```bash
odctl up ag-ui-kit desflow-lite
```

Open `http://127.0.0.1:8091`, and log in as `user` with the password `password`. The list shows Support Desk, Warehouse Operations and Delivery Dispatch. Their status is Starting until the gallery has loaded their data.

The examples use the model `qwen3.5:4b` of [Ollama](https://ollama.com/) on the host. After this command, open one and send a message:

```bash
ollama pull qwen3.5:4b
```

[Examples](../examples/index.md) has messages to send, and runs an example with another model. `odctl up ag-ui-kit` alone starts the gallery without the services. Uploaded apps then work, and each example says which service does not answer.

---

## Add an App

An app is a folder with an agent, a chat, a `requirements.txt` and an `app.yaml`. [App Format](gallery.md#app-format) shows the four files of an app with the name `invoices`. The field `gallery` of its `app.yaml` holds the address and the login of the gallery that odctl starts:

```yaml title="docs/snippets/gallery/invoices/app.yaml"
title: Invoices
description: Answers questions about unpaid invoices
icon: 🧾
agent: agent.py
web: web.py
env:
  llm_model: <provider>:<model>  # such as anthropic:claude-sonnet-5-6
  llm_api_key:                   # for a model in the cloud
  currency: Australian dollars   # an entry that agent.py reads
gallery:
  url: http://127.0.0.1:8091
  user: user
  password: password
```

Install the command, and upload the folder:

=== "uv"

    ```bash
    uv tool install "ag-ui-kit[gallery]"
    ag-ui-kit apps upload invoices
    ```

=== "pip"

    ```bash
    pip install "ag-ui-kit[gallery]"
    ag-ui-kit apps upload invoices
    ```

The app is then in the list under Custom Apps.

---

<a id="set-the-model"></a>

## Choose the Model

`env` in the `app.yaml` of an app holds its model and the key of the provider. No setting of odctl changes them:

| `llm_model` | `llm_api_key` |
|---|---|
| `ollama:qwen3.5:4b` | none |
| `anthropic:claude-sonnet-5-6` | the key of Anthropic |
| `openai:gpt-5.6-sol` | the key of OpenAI |
| `google:gemini-3.8-flash` | the key of Google |

After a change, upload the folder again. [Models and Keys](gallery.md#models-and-keys) describes another address of Ollama, and why a file with a key stays out of git. On Linux, Ollama has to [listen on more than `127.0.0.1`](docker.md#start-the-chat).

---

## Connect to an Agent

An agent that already runs needs a folder with only an `app.yaml`, such as `order-assistant`:

```yaml title="docs/snippets/gallery/order-assistant/app.yaml"
title: Order Assistant
description: Answers questions about the orders of a shop
icon: 📦
agent: http://host.docker.internal:8000/
colors:
  primary: "#0f766e"
headers:
  Authorization: Bearer my-token
gallery:
  url: http://127.0.0.1:8091
  user: user
  password: password
```

`agent` is the address as the container of the gallery reaches it:

| Where the agent runs | Address |
|---|---|
| on the host | `http://host.docker.internal:8000/` |
| in a container of the network `odctl` | `http://my-agent:8000/`, with the name of the container |

```bash
ag-ui-kit apps upload order-assistant
```

[Agent That Already Runs](gallery.md#agent-that-already-runs) lists the fields for the colours, the logo and the headers. [Connect to an Agent](docker.md#connect-to-an-agent) describes on which address an agent on Linux has to listen. A container of another Compose file joins the network `odctl` as an external network.

---

<a id="let-the-agent-read-services"></a>

## Read Services from an App

An app in the gallery reaches the services of odctl in the network `odctl`. Start their profile, such as PostgreSQL:

```bash
odctl up postgres
```

| Service | Profile | From the host | In the gallery |
|---|---|---|---|
| PostgreSQL | `postgres` | `127.0.0.1:5432` | `postgres:5432` |
| Kafka | `kafka-lite` | `127.0.0.1:9092` | `broker-1:19092` |
| Iceberg REST catalog | `catalog` | `http://127.0.0.1:8181` | `http://catalog:8181` |
| Valkey | `valkey` | `127.0.0.1:6379` | `valkey:6379` |

Write the address into `env` of `app.yaml` under any name. The entry `database_url: postgresql://user:password@postgres:5432/odctl` is the variable `DATABASE_URL` in the programs of the app.

---

<a id="change-other-settings"></a>

## Change the Settings of the Gallery

[Agent Chat](https://jaehyeon.me/odctl/latest/guides/ag-ui-kit/) in the docs of odctl describes the title, the users and the version of the gallery. [Settings](settings.md#gallery) lists what the gallery takes.

---

<a id="stop-the-chat"></a>

## Stop the Gallery

The uploaded apps and their conversations are in the volume `ag-ui-kit-data`. The first command keeps it, and the second one removes it too:

```bash
odctl down ag-ui-kit desflow-lite
odctl down ag-ui-kit --volumes
```

`odctl down --all` stops every profile, with PostgreSQL and the data in it.
