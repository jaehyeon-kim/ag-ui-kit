# Services and Chat Server

ag-ui-kit runs without other services. Two things can run beside it in Docker:

- **Services of the examples:** the [examples](https://jaehyeon.me/ag-ui-kit/latest/examples/index.md) read their data from PostgreSQL, which a [desflow](https://jaehyeon.me/desflow/) server fills with a simulation.
- **Chat server:** a web chat with a login, for an agent that is already served.

[odctl](https://jaehyeon.me/odctl/) starts both. It is a command that starts groups of services with Docker Compose. Each group is a **profile**.

______________________________________________________________________

## Install odctl

Docker has to run. Install odctl once:

```bash
uv tool install odctl
```

```bash
pip install odctl
```

The `requirements.txt` of each example installs odctl too. Only a changed setting needs files of odctl in the project, and [Use with odctl](https://jaehyeon.me/ag-ui-kit/latest/server/use-with-odctl/#set-the-model) shows how to get them.

______________________________________________________________________

## Start a Profile

| Profile        | Start                   | What it runs                                              | Address on the host                                         |
| -------------- | ----------------------- | --------------------------------------------------------- | ----------------------------------------------------------- |
| `desflow-lite` | `odctl up desflow-lite` | the desflow server and PostgreSQL, for the three examples | desflow at `http://127.0.0.1:8090`, PostgreSQL at port 5432 |
| `ag-ui-kit`    | `odctl up ag-ui-kit`    | the chat server and an example agent                      | the chat at `http://127.0.0.1:8091`                         |

The login of all of them is `user` with the password `password`.

- **For an example,** `odctl up desflow-lite` is one of the steps on its page, such as [Support Desk](https://jaehyeon.me/ag-ui-kit/latest/examples/support-desk/#runnable-example).
- **For the chat server,** [Use with odctl](https://jaehyeon.me/ag-ui-kit/latest/server/use-with-odctl/index.md) sets the model of the example agent, and connects the chat to another agent.

The chat server also runs [without odctl](https://jaehyeon.me/ag-ui-kit/latest/server/docker/index.md), from a Compose file.

______________________________________________________________________

## Stop the Services

`odctl down` with the name of a profile removes its containers. The conversations of `ag-ui-kit` stay in a volume, which `--volumes` removes too:

```bash
odctl down ag-ui-kit
odctl down ag-ui-kit --volumes
```

The data of `desflow-lite` is in its containers, so it goes with them. `odctl down --all` stops every profile.
