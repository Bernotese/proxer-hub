# Caddy

Caddy web server and reverse proxy that gets its HTTPS certificates by itself.

Installs Caddy from its official repository and writes /etc/caddy/Caddyfile. "Sites" has one site
per line, `name = target`. A target is an address (http://10.0.0.5:3000, or 10.0.0.5:3000 for the
same) that Caddy passes requests on to, or a folder on the machine (/srv/www) that it serves.
Several names share a target with commas, a bare port (:8080) is a site for every name on that
port, always over plain HTTP. Without any site Caddy shows its welcome page on port 80.

HTTPS, for all named sites:
"public" gets certificates from Let's Encrypt or ZeroSSL and renews them. The names must be public
and ports 80 and 443 reachable from the internet; wildcards do not work this way.
"internal" issues them from Caddy's own certificate authority, for names like app.lab. Browsers
accept it once they trust /var/lib/caddy/.local/share/caddy/pki/authorities/local/root.crt.
"files" uses a certificate that is on the machine already, by default the one the TLS certificate
module (ssl) writes, which may be a wildcard. Put caddy under "Services to reload" there, so a
renewed certificate is used. The private key may stay readable by root only: Caddy gets a copy in
/run/caddy-tls at every start and reload.
"off" serves plain HTTP.
With HTTPS, requests to port 80 are redirected.

The new file is checked with `caddy validate` before it is used: when Caddy rejects it, the step
fails with the message and the running Caddy keeps its old configuration. A change is a reload
without interruption. With the firewall module (ufw), allow
80/tcp, 443/tcp and 443/udp (HTTP/3) there.

- **Category:** Web
- **Runs on:** ubuntu, debian
- **Not together with:** [nginx](../nginx), [apache](../apache)
- **Ports:** 80/tcp (HTTP), 443/tcp (HTTPS), 443/udp (HTTP/3)
- **More:** https://caddyserver.com

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Sites | `sites` | text |  | One per line: name = target. A target is http(s)://host:port, host:port or a folder like /srv/www |
| HTTPS certificates | `https` | choice: public, internal, files, off | `"public"` | public = Let's Encrypt, internal = Caddy's own authority, files = a certificate on the machine, off = plain HTTP |
| E-mail for Let's Encrypt (optional) | `email` | string |  | Contact address of the ACME account |
| Certificate file (HTTPS = files) | `cert_path` | string | `"/etc/ssl/proxer/fullchain.pem"` | Certificate followed by its chain |
| Private key file (HTTPS = files) | `key_path` | string | `"/etc/ssl/proxer/privkey.pem"` |  |
| Accept self-signed certificates of https targets | `insecure_targets` | bool | `false` | e.g. for the web UI of Proxmox |
| Compress responses | `compress` | bool | `true` |  |
| Extra Caddyfile blocks | `extra` | text |  | Added at the end of the Caddyfile as it is |

## What it does on the machine

1. Prerequisites
2. Caddy repository
3. Install Caddy
4. New configuration
5. Configuration checked and in place
6. Service settings folder
7. Certificate for the service
8. Caddy running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Caddy
- Welcome page
- Site (each)
