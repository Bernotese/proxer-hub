# Router

A small router between your home network and a network of your own, with NAT, a firewall, port forwarding, DHCP and DNS.

The machine needs two network cards before you install the app (tab Network & access of the machine):

- Card 0 leads outside, for example on vmbr0 into your home network. It has DHCP or a static address, and the gateway.
- Card 1 leads into your own network, on an internal bridge or an SDN VNet, for example vmbr1 without a physical port. It
  needs a static address and no gateway, for example 10.10.0.1/24.

Add the second card, roll the machine out and restart it. Without the address on card 1 the installation stops and says so.

The other machines get a card on the same internal bridge. With DHCP switched on they need no further settings: address,
gateway and DNS come from this machine. Without it give each a static address and this machine's address on card 1
(10.10.0.1) as gateway.

Proxer reaches machines behind the router only when your network knows the way. Add a static route for the inner network,
for example 10.10.0.0/24 via this machine's outer address, on your home router or in the Proxer container. With the
firewall on, enter Proxer's address under "Allowed from outside" too, for example 192.0.2.20/32.

You can switch DHCP, DNS and the firewall on and off later. What is switched off is taken off the machine by the next
installation. The other parts go on. Machines keep their address and DNS server until they renew their lease, which can
take half a day; a restart does it at once.

If the router modules are in your workspace already, update them on the Hub view first: before version 1.2.0 they cannot
be taken off again. If the machine has them in its own module list, Proxer can make them part of the app.

Do not use the module Firewall (ufw) on this machine as well: both would decide about the same ports.

Removing the app takes everything it set up off the machine. The machines behind it then have no way outside.

- **Category:** Network
- **Modules:** [router](../../modules/router), [router-firewall](../../modules/router-firewall), [port-forward](../../modules/port-forward), [dns-forwarder](../../modules/dns-forwarder), [dhcp-server](../../modules/dhcp-server)
- **Machine:** 1 cores, 1 GB of memory, 10 GB disk

## Questions

| Question | Key | Type | Default | Notes |
|---|---|---|---|---|
| Give out addresses (DHCP) | `dhcp` | bool | `true` | Only one DHCP server may be on the inner network |
| First address given out | `dhcp_start` | string |  | Empty = .100 of the inner network |
| Last address given out | `dhcp_end` | string |  | Empty = .200 of the inner network |
| Always the same address | `static_leases` | list |  | MAC=IP or MAC=IP=hostname |
| Answer names (DNS) | `dns` | bool | `true` | Without it machines are told to ask 9.9.9.9 and 1.1.1.1 |
| Servers DNS asks | `dns_upstream` | list |  | Empty = the ones this machine uses itself |
| Domain of the inner network | `local_domain` | string |  | Machines that got their address here are then found as <name>.<domain> |
| Firewall | `firewall` | bool | `true` | From outside only SSH to the router and the port forwards get through |
| Allowed from outside | `allow_from_wan` | list |  | Who may reach the inner network through the firewall, e.g. Proxer's address |
| Open ports of the router | `open_ports` | list |  | For services on the router itself, SSH is always open |
| Port forwards | `forwards` | list |  | OUTER PORT[/tcp\|udp]=INNER ADDRESS[:PORT] |
| Hide the inner network behind the router (NAT) | `nat` | bool | `true` | Off only when your home network has a route to the inner one |
| Card that leads outside | `wan` | string | `"0"` | Card number or interface name Required. |
| Card of the inner network | `lan` | string | `"1"` | Card number or interface name Required. |
