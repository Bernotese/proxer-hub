# Firewall (ufw)

Blocks incoming traffic except SSH and the ports you list.

Sets ufw to deny incoming and allow outgoing traffic, always allows SSH (the machine's SSH port,
22/tcp unless set otherwise under Access) so Proxer keeps access, then allows each listed port. Ports removed from the list stay open until you run
`ufw delete allow <port>` on the machine. Docker publishes container ports past ufw, so this does
not protect ports published with `docker run -p`. On a router (module router) ufw also filters
forwarded traffic: the router module then adds the `ufw route allow` rules it needs.

- **Category:** Security
- **Runs on:** ubuntu, debian

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Allowed ports | `allow` | list |  | e.g. 80/tcp, 443/tcp, 9100/tcp, 51820/udp |
| Only from this network (optional) | `allow_from` | string |  | CIDR, e.g. 192.168.1.0/24; empty = from anywhere |

## What it does on the machine

1. Install ufw
2. Default policies
3. Allow SSH
4. Allowed ports
5. Allowed ports from the network
6. Firewall on

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Firewall is on
