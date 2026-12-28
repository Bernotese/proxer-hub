# Router (forwarding and NAT)

Turns the machine into a small router between two networks, e.g. an internal Proxmox bridge and your home network.

The machine needs two network cards (tab Network & access of the machine). Card 0 is the WAN side, for
example on vmbr0 (your home network) with DHCP or a static address and the default gateway.
Card 1 is the LAN side on an internal bridge or SDN VNet (e.g. vmbr1 without physical ports)
with a static address and no gateway, e.g. 10.10.0.1/24. The address comes from cloud-init, so
set it in the machine's networks; this module does not edit netplan or ifupdown. Other machines
on the internal bridge use the router's LAN address (10.10.0.1) as their gateway, either set
statically on their card or handed out by the DHCP server module.

This module does the routing itself: IPv4 forwarding (/etc/sysctl.d/90-proxer-router.conf) and,
unless turned off, NAT (masquerade) from the LAN out of the WAN interface. The rule lives in its
own nftables table `inet proxer_router` in /etc/proxer/router.nft, loaded by
proxer-router.service. Only that table is replaced, so existing ufw or nftables rules are left
alone; Debian's nftables.service (which flushes the whole ruleset) is not used.

Everything else a router does is in its own module, added to the same machine as needed: DHCP
server (dhcp-server), DNS forwarder (dns-forwarder), Router firewall (router-firewall) and Port
forwards (port-forward). Each has its own configuration file, so one can be changed or left out
without touching the others.

With the firewall module (ufw) on the same machine, ufw also filters forwarded traffic (its
default forward policy is drop). The router then adds `ufw route allow in on <lan> out on <wan>`.

Proxer reaches the LAN machines only when your network knows the way: add a static route for the
LAN network (e.g. 10.10.0.0/24) via the router's WAN address on your home router or in the Proxer
container, and with the router firewall on, list Proxer's address under "Allowed from the WAN".
Interfaces: "0" and "1" are card numbers of the machine (matched by MAC address on the guest),
or give interface names such as ens18.

Removing the module takes the rules, their service and the ufw rule away. Forwarding is switched off at once, or with
the next restart when Docker, virtual machines or a VPN on the machine use it too. nftables stays installed.

- **Category:** Network
- **Runs on:** ubuntu, debian

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| WAN interface | `wan` | string | `"0"` | Card number (0 = net0) or interface name |
| LAN interface | `lan` | string | `"1"` | Card number (1 = net1) or interface name |
| NAT (masquerade) from the LAN to the WAN | `nat` | bool | `true` |  |

## What it does on the machine

1. WAN and LAN are different interfaces
2. LAN interface has an IPv4 address
3. Install nftables
4. IPv4 forwarding at boot
5. IPv4 forwarding now
6. NAT rules
7. Rules service
8. Rules loaded
9. ufw allows routing from the LAN to the WAN (only when ufw is installed)

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Routing and NAT

## Removal

What a run does to take it off a machine:

1. NAT rules unloaded
2. Rules and their service
3. Forwarding not at boot any more
4. Forwarding off (unless bridges or tunnels of other software use it)
5. ufw rule for the LAN
