# Login and HTTPS

The chat server needs a login on every address that other computers can reach. It refuses to start there without one, unless `AG_UI_KIT_ALLOW_NO_LOGIN` is `true`. The [Compose file](https://jaehyeon.me/ag-ui-kit/latest/server/docker/#start-the-chat) sets this variable, because it publishes the port on `127.0.0.1`, where only the host reaches it. The other containers of the file can open the chat too.

The files of this page stand beside `compose.yaml`, and each adds one kind of login:

| Login                             | Variables                              | Suits                           |
| --------------------------------- | -------------------------------------- | ------------------------------- |
| [one user](#one-user)             | `AG_UI_KIT_USER`, `AG_UI_KIT_PASSWORD` | one person, or a shared account |
| [a file of users](#file-of-users) | `AG_UI_KIT_USERS`                      | a few people                    |
| [a login proxy](#login-proxy)     | `AG_UI_KIT_USER_HEADER`                | an existing login               |

______________________________________________________________________

## One User

The name and the password are variables. Save this file as `login.yaml` beside `compose.yaml`:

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

______________________________________________________________________

## File of Users

Write a file `users.txt` with a line `name:password` for each. The user 1000 of the container has to be able to read it. Save this file as `users.yaml`, and name it in `COMPOSE_FILE` in place of `login.yaml`:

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

______________________________________________________________________

## Rules of a Login

- **Conversations:** each user sees only their own. Those from before the login stay in the file, but no user sees them.
- **End of a login:** after seven days, when the user presses **Log out**, or when the container starts again.
- **Wrong passwords:** after ten from one address within a minute, the chat takes no more from there for up to a minute.

______________________________________________________________________

## HTTPS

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
