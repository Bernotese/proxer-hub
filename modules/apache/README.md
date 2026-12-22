# Apache

Apache HTTP server with a static site or a reverse proxy.

Replaces the default site (000-default). For a reverse proxy the proxy, proxy_http, proxy_wstunnel
and headers modules are enabled. The configuration is tested (apache2ctl configtest) before every reload.

- **Category:** Web
- **Runs on:** ubuntu, debian
- **Not together with:** [nginx](../nginx)
- **Ports:** 80/tcp (HTTP)

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Server name | `server_name` | string | `"localhost"` |  |
| Reverse proxy target (empty = static site) | `proxy_pass` | string |  | e.g. http://127.0.0.1:3000 |

## What it does on the machine

1. Install Apache
2. Proxy modules
3. Site
4. Apache running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Web page
- Page behind the proxy
