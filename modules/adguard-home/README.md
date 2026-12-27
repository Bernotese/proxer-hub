# AdGuard Home

DNS server for your network that blocks ads and trackers, with a web page and your own DNS names.

After the first run AdGuard Home answers DNS questions on port 53 and its page is on port 3000 of the machine, for
example http://192.0.2.10:3000. Log in with the administrator you name here; there is no setup page. Then give the machine's address to your devices as DNS server,
usually in the DHCP settings of the router. The machine needs a fixed address for that.

The easiest password: click the key next to the field, name a new secret such as adguard/admin and let Proxer generate
it. Change the password here, not in AdGuard Home, which has no page for it: the next run sets it. DNS pauses for
a moment then.

To let Proxer manage DNS names in it, create the connection yourself: Settings, Connections, New connection, type
AdGuard Home. Endpoint: the address of the web page, for example
http://192.0.2.10:3000 (not port 53). User name: the
administrator. Secret: the entry with the password, adguard/admin in the example. Test connection says whether it works.

"Upstream servers", "Bootstrap servers" and "Networks that may ask" count for the first run only. From then on AdGuard Home
owns its settings: what you change on its page, filters, clients and the DNS rewrites Proxer adds stay. The port and
address of the web page, the administrator's password and the version are always as set here.

Meant for your own network. "Networks that may ask" lets in private addresses only; later you find it in AdGuard Home
under Settings, DNS, Access settings. Leave 127.0.0.0/8 in it, because Proxer's own
check asks from there. Devices that ask over a public IPv6 address have to be added there. Never forward port 53 from the internet to this machine. With the firewall module, allow 53/tcp, 53/udp and 3000/tcp.

On Ubuntu systemd-resolved holds port 53. The module ends only that listener. The machine itself goes on asking the
DNS servers of its network settings, so it can resolve names even when AdGuard Home is stopped. Those should
not be this machine alone. When another DNS server holds the port, such as the module DNS forwarder, the run stops
before it touches DNS. The module DHCP server fits next to it.

Updates come with new versions of this module; AdGuard Home's own updater is off, so the two do not work against each
other. If you do not want to wait, enter a newer version and its checksum. A new version that does not answer
is taken back, with the settings from before. Going back to an older version is not possible, because it cannot
read the newer settings.

AdGuard Home runs as the user adguard-home, not as root. A certificate for its encryption settings has to be readable for
that user, for example with the module Certificates and the group adguard-home.

A backup needs /var/lib/adguard-home. Removing the module keeps this folder with settings, filters, query log and statistics,
and gives port 53 back to systemd-resolved; installed again, everything is as before. Give your devices
another DNS server first. When the machine itself has no other one, the removal stops before it changes anything.

- **Category:** Network
- **Runs on:** ubuntu, debian
- **Not together with:** [dns-forwarder](../dns-forwarder)
- **Ports:** 53/udp (DNS), 53/tcp (DNS), 3000/tcp (Web page and API)
- **More:** https://github.com/AdguardTeam/AdGuardHome

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Administrator | `admin_user` | string | `"admin"` | Another name later adds a second one, the old one stays Required. |
| Password of the administrator | `admin_password` | secret |  | Up to 72 bytes (ü or é count as two). A new value is set with the next run Required. |
| Port of the web page | `web_port` | int | `3000` |  |
| Listen address of the web page | `listen_address` | string |  | Empty = every address of the machine. DNS always answers on all |
| Upstream servers (first run) | `upstream` | list | `["https://dns10.quad9.net/dns-query"]` | Where questions go that AdGuard Home cannot answer: 9.9.9.9, https://..., tls://..., or [/lab.example/]192.0.2.1 for one domain Required. |
| Bootstrap servers (first run) | `bootstrap` | list | `["9.9.9.10", "149.112.112.10"]` | Find the address of upstream servers that are given by name |
| Networks that may ask (first run) | `allowed_networks` | list | `["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7", "fe80::/10"]` | CIDR or address. Empty = everybody who can reach the machine |
| Newer version | `version` | string |  | Empty = 1.0.3, the version of this module. Counts only while it is newer than that |
| Checksum of the newer version | `sha256` | string |  | SHA-256 of AdGuardHome_linux_amd64.tar.gz (or arm64), from checksums.txt of the release on GitHub |

## What it does on the machine

1. AdGuard Home has a program for this machine
2. A newer version comes with its checksum
3. Prerequisites
4. Helper of this module
5. No other program uses port 53 or the port of the web page
6. Program folder
7. Release of AdGuard Home
8. User adguard-home
9. Data folder
10. Service
11. systemd knows the service
12. Port 53 is not held by systemd-resolved
13. Program in the wanted version
14. First settings (AdGuard Home owns them afterwards)
15. Password of the administrator
16. AdGuard Home running
17. AdGuard Home has started with the first settings

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- AdGuard Home
- DNS answers
- Web page

## Removal

What a run does to take it off a machine:

1. This machine has another DNS server than itself
2. Service stopped
3. systemd-resolved as before
4. Service, program and helper (settings and data stay in /var/lib/adguard-home)
