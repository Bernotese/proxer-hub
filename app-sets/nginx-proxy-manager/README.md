# Nginx Proxy Manager

Reverse proxy with a web page. Your domains lead to the right machine, with certificates from Let's Encrypt.

The admin page is on port 81 of the machine, for example http://192.0.2.10:81. Log in with the mail address you
enter here. Proxer generates the password: it is in the secret store under `inputs/_app.<app>/admin_password`.
There is no default login and no open setup page. Both are used on the first start only. Nginx Proxy Manager
writes this first password into its own log, so change it after the first login (menu at the top right).

To let Proxer manage the proxy hosts, create the connection yourself. First add a user for Proxer in Nginx Proxy
Manager (Users, Add User): an administrator, with a password and without two-factor authentication. Put that
password into the secret store, for example as npm/password. Then in Proxer: Settings, Connections, New
connection, type Nginx Proxy Manager. Endpoint: the address of the admin page, for example http://192.0.2.10:81
(not port 80 or 443). User name: the mail address of that user. Secret: npm/password. Test connection says whether
it works.

Ports 80 and 443 have to be free. When nginx, Apache, Caddy or another proxy runs on the machine, the installation
stops with "address already in use" or "port is already allocated". Remove the other one or use another machine.
Other ports are possible, but then a router or proxy in front has to send 80 and 443 there.

Let's Encrypt takes the mail address of the user who asks for a certificate, so use a real one. A certificate over
HTTP needs port 80 reachable from the internet, one over DNS does not. Only ports 80 and 443 belong into the port
forwarding of a router, never the admin page. Docker opens its ports past the firewall module. The admin
page speaks plain HTTP and everybody who reaches the machine reaches its login, so keep the machine in a network you
trust.

In a proxy host enter the address of the target machine, not 127.0.0.1: that is the container itself. This also
holds for services on this machine. Streams (TCP and UDP without HTTP) need their port in "Ports for streams".

A DNS name for the admin page itself is possible once the connection exists. The page also stays reachable by
address and port, so you get in when the proxy host is broken.

A backup needs the folders data (database, proxy hosts, keys) and letsencrypt (certificates) in `/opt/stacks/<app>`.
The database is one SQLite file, so stop the app for a copy or back up the whole machine.

Removing the app keeps both folders. An app with the same name starts with everything that was there, and with the
logins from before.

- **Category:** Web
- **Modules:** [docker](../../modules/docker), [compose-app](../../modules/compose-app)
- **Containers:** `docker.io/jc21/nginx-proxy-manager:2.17.1`
- **Machine:** 1 cores, 1 GB of memory, 16 GB disk
- **More:** https://nginxproxymanager.com

## Questions

| Question | Key | Type | Default | Notes |
|---|---|---|---|---|
| Mail address of the administrator | `admin_email` | string | `"admin@example.org"` | The login. Enter your own, certificates are requested with it Required. |
| HTTP port | `http_port` | int | `80` |  |
| HTTPS port | `https_port` | int | `443` |  |
| Port of the admin page | `admin_port` | int | `81` |  |
| Ports for streams | `stream_ports` | list |  | Only for streams. 25565 is TCP, 51820/udp is UDP, 5000-5010 a range |
| Time zone | `timezone` | string | `"Etc/UTC"` |  |
