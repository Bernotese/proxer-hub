# Router firewall

Firewall of a router. Forwarding is dropped except LAN to WAN and replies, and the router's own ports are limited.

For a machine with the Router module. Forwarded traffic is dropped except from the LAN to the WAN,
replies, port forwards (Port forwards module) and the networks under "Allowed from the WAN". The
router's own ports are limited to SSH (the machine's SSH port, so Proxer keeps access), ping, DHCP
and DNS from the LAN, and the ports you list. With "Allow everything from the LAN" the LAN reaches
every port of the router.

The rules live in their own nftables table `inet proxer_router_fw` in /etc/proxer/router-firewall.nft,
loaded by proxer-router-firewall.service. Only that table is replaced; ufw and other rules stay.
Use either this module or the Firewall (ufw) module for the router's own ports, not both.

Proxer configures the LAN machines through the router: list Proxer's address (e.g.
192.168.1.20/32) under "Allowed from the WAN", or it cannot reach them any more.

Removing the module takes its rules and their service away: the machine then forwards everything again, and its own
ports are open to both sides. nftables stays installed.

- **Category:** Network
- **Runs on:** ubuntu, debian
- **Needs:** [router](../router)

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| WAN interface | `wan` | string | `"0"` | Card number (0 = net0) or interface name |
| LAN interface | `lan` | string | `"1"` | Card number (1 = net1) or interface name |
| Allow everything from the LAN to the router | `trust_lan` | bool | `true` |  |
| Open ports on the router | `input_allow` | list |  | e.g. 80/tcp, 51820/udp; SSH is always open |
| Allowed from the WAN to the LAN | `allow_from_wan` | list |  | Networks or hosts (CIDR), e.g. Proxer's address 192.168.1.20/32 so it can configure LAN machines |

## What it does on the machine

1. Install nftables
2. Firewall rules
3. Rules service
4. Rules loaded

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Rules loaded

## Removal

What a run does to take it off a machine:

1. Firewall rules unloaded
2. Rules and their service
