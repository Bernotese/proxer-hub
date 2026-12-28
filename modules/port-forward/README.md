# Port forwards

Forwards ports that arrive on the WAN interface of a router to machines in the LAN.

For a machine with the Router module. Each entry is `WANPORT[/tcp|udp]=LANIP[:PORT]`, e.g.
`8080/tcp=10.10.0.10:80` (tcp and the same port when left out). The rules (destination NAT) live in
their own nftables table `inet proxer_portfwd` in /etc/proxer/port-forward.nft, loaded by
proxer-port-forward.service. Only that table is replaced.

The Router firewall module lets forwarded ports through by itself. With the Firewall (ufw) module
on the router, this module adds the `ufw route allow` rule each forward needs. Forwards taken out
of the list stop working at once; their ufw route rule stays until you delete it on the machine.

Removing the module takes its rules, their service and the ufw route rules of the forwards in the list away.

- **Category:** Network
- **Runs on:** ubuntu, debian
- **Needs:** [router](../router)

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| WAN interface | `wan` | string | `"0"` | Card number (0 = net0) or interface name |
| LAN interface | `lan` | string | `"1"` | Card number (1 = net1) or interface name |
| Port forwards from the WAN | `forwards` | list |  | WANPORT[/tcp\|udp]=LANIP[:PORT], e.g. 8080/tcp=10.10.0.10:80 |

## What it does on the machine

1. Install nftables
2. Port forward rules
3. Rules service
4. Rules loaded
5. ufw allows the port forwards (only when ufw is installed)

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Rules loaded

## Removal

What a run does to take it off a machine:

1. Port forwards unloaded
2. Rules and their service
3. ufw rules of the port forwards
