# DHCP server

Hands out addresses, gateway and DNS servers on one network of the machine (dnsmasq), e.g. the LAN of a router.

Runs dnsmasq as DHCP server on one interface, by default card 1 (the LAN side of a machine with
the Router module). The interface needs a static address (tab Network & access of the machine); the range,
netmask and gateway handed out follow from it unless you set them.

Without a range the server hands out .100 to .200 of the network (the upper half of a network
smaller than /24). The gateway handed out is the machine's own address on that interface, which is
right on a router. DNS servers handed out: with the DNS forwarder module on the same machine the
machine itself, else 9.9.9.9 and 1.1.1.1, unless you list your own.

Static leases give a machine always the same address: `MAC=IP` or `MAC=IP=hostname`, e.g.
`bc:24:11:aa:bb:cc=10.10.0.20=db01`.

The configuration is /etc/dnsmasq.d/proxer-dhcp.conf. dnsmasq listens on that interface only, so it
does not clash with systemd-resolved on 127.0.0.53; without the DNS forwarder module its DNS part is
off. With the firewall module (ufw) on the machine, DHCP is allowed on the interface.

Removing the module takes its configuration away. dnsmasq goes on when the DNS forwarder module or a configuration of
your own uses it, else it is switched off; the package stays. Machines keep their address until their lease ends.

- **Category:** Network
- **Runs on:** ubuntu, debian
- **Ports:** 67/udp (DHCP)

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Interface | `interface` | string | `"1"` | Card number (1 = net1) or interface name |
| Range start | `start` | string |  | Empty = .100 of the network |
| Range end | `end` | string |  | Empty = .200 of the network |
| Lease time | `lease` | string | `"12h"` | e.g. 12h, 1d, 30m or infinite |
| Gateway handed out | `gateway` | string |  | Empty = the machine's address on the interface |
| DNS servers handed out | `dns` | list |  | Empty = the machine itself with the DNS forwarder module, else 9.9.9.9 and 1.1.1.1 |
| Static leases | `static_leases` | list |  | MAC=IP or MAC=IP=hostname, e.g. bc:24:11:aa:bb:cc=10.10.0.20=db01 |

## What it does on the machine

1. Interface has an IPv4 address
2. Configuration of the former router module removed
3. DHCP configuration
4. Install dnsmasq
5. dnsmasq uses the system resolver as upstream
6. dnsmasq running
7. ufw allows DHCP (only when ufw is installed)

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- DHCP server
- Listens for DHCP requests

## Removal

What a run does to take it off a machine:

1. DHCP configuration
2. dnsmasq off (unless something else has configured it)
3. ufw rule for DHCP
