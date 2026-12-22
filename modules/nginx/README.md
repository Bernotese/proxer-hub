# Nginx

Nginx web server with a static site or a reverse proxy.

Replaces the default site. With a reverse proxy target, every request is passed on with the usual
forwarding headers (Host, X-Real-IP, X-Forwarded-For/Proto) and WebSocket upgrades; otherwise
/var/www/html is served. The configuration is tested (nginx -t) before every reload.

- **Category:** Web
- **Runs on:** ubuntu, debian
- **Not together with:** [apache](../apache)
- **Ports:** 80/tcp (HTTP)

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Server name | `server_name` | string | `"_"` | Host names separated by spaces; _ = any |
| Reverse proxy target (empty = static site) | `proxy_pass` | string |  | e.g. http://127.0.0.1:3000 |
| Max upload size | `max_body_size` | string | `"10m"` |  |

## What it does on the machine

1. Install nginx
2. Default site
3. Default site enabled
4. Nginx running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Web page
- Page behind the proxy
