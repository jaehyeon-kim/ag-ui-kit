# Services and Chat Server

ag-ui-kit runs without other services. Two things can run beside it in Docker:

- **Gallery:** a page with a login that lists apps with their agents, and opens them. It holds the three [examples](../examples/index.md), and takes other apps and agents.
- **Services of the examples:** the examples read their data from PostgreSQL, which a [desflow](https://jaehyeon.me/desflow/) server fills with a simulation.

[odctl](https://jaehyeon.me/odctl/) starts both. It is a command that starts groups of services with Docker Compose. Each group is a **profile**.

---

## Install odctl

Docker has to run. Install odctl once:

=== "uv"

    ```bash
    uv tool install odctl
    ```

=== "pip"

    ```bash
    pip install odctl
    ```

`odctl info` has to show version 1.17.0 or later. `uv tool upgrade odctl` or `pip install --upgrade odctl` brings an older one up to date.

---

## Start a Profile

One command starts the gallery and the services of its examples:

```bash
odctl up ag-ui-kit desflow-lite
```

Open `http://127.0.0.1:8091`, and log in as `user` with the password `password`.

| Profile | What it runs | Address on the host |
|---|---|---|
| `ag-ui-kit` | the gallery with the three examples | the gallery at `http://127.0.0.1:8091` |
| `desflow-lite` | the desflow server and PostgreSQL, which the examples need | desflow at `http://127.0.0.1:8090`, PostgreSQL at port 5432 |

The login of all of them is `user` with the password `password`.

- **Try an example:** [Examples](../examples/index.md) names the model that they need, and has messages to send.
- **Add an app or an agent:** [Use with odctl](../server/use-with-odctl.md) shows each step.
- **One chat for one agent:** the [chat server](../server/index.md) also runs [from a Compose file](../server/docker.md) or as a command.

---

## Stop the Services

`odctl down` with the name of a profile removes its containers. The uploaded apps and their conversations stay in a volume, which `--volumes` removes too:

```bash
odctl down ag-ui-kit
odctl down ag-ui-kit --volumes
```

The data of `desflow-lite` is in its containers, so it goes with them. `odctl down --all` stops every profile.
