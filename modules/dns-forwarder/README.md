# DNS forwarder

Answers DNS queries on one network of the machine and forwards them upstream (dnsmasq), e.g. for the LAN of a router.

Runs dnsmasq as a caching DNS forwarder on one interface, by default card 1 (the LAN side of a
machine with the Router module). Queries go to the upstream servers you list, or to the machine's
own resolver (from DHCP or cloud-init) when the list is empty.

The machine's own name (and <name>.<local domain>) resolves to its address on that interface; its
/etc/hosts is not served (it maps the name to 127.0.1.1). With a local domain and the DHCP server
module on the same machine, the names of DHCP clients resolve as <name>.<domain>, and queries for
that domain never leave the network.

The configuration is /etc/dnsmasq.d/proxer-dns.conf. dnsmasq listens on that interface only, so it
does not clash with systemd-resolved on 127.0.0.53. With the firewall module (ufw) on the machine,
DNS is allowed on the interface.

Removing the module takes its configuration away. dnsmasq goes on when the DHCP server module or a configuration of
your own uses it, else it is switched off; the package stays. The DHCP server goes on telling machines to ask this one
for names until it is set up again (run the modules of the machine; an app does it by itself).

- **Category:** Network
- **Runs on:** ubuntu, debian
- **Ports:** 53/udp (DNS), 53/tcp (DNS)

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Interface | `interface` | string | `"1"` | Card number (1 = net1) or interface name |
| Upstream DNS servers | `upstream` | list |  | Empty = the machine's own resolver (from DHCP or cloud-init) |
| Local domain | `local_domain` | string |  | Names of DHCP clients resolve as <name>.<domain>; queries for it never leave the network |
| Cached names | `cache_size` | int | `1000` | 0 = no cache |

## What it does on the machine

1. Interface has an IPv4 address
2. Configuration of the former router module removed
3. DNS configuration
4. Install dnsmasq
5. dnsmasq uses the system resolver as upstream
6. dnsmasq running
7. ufw allows DNS (only when ufw is installed)

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- DNS answers

## Removal

What a run does to take it off a machine:

1. DNS configuration
2. dnsmasq off (unless something else has configured it)
3. ufw rule for DNS
