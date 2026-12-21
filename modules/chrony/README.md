# Time server (chrony)

Keeps the machine's clock exact with chrony and serves the time to your network over NTP.

Installs chrony, which replaces systemd-timesyncd, and writes /etc/chrony/chrony.conf. The machine
takes the time from "Time sources" and answers NTP requests (port 123/udp) from "Networks that may
ask", by default all private ones. Empty that list and the machine only keeps its own clock.

Point the other machines, the router's DHCP or devices at this machine as their NTP server.
With the firewall module (ufw), allow 123/udp there. `chronyc sources` on the machine shows the
time sources, `chronyc clients` who asked.

"Keep serving without internet" lets it go on answering from its own clock when no source can be
reached, so the machines of the network stay in step with each other.

NTS signs the answers of the time sources. Every source must support it, e.g. time.cloudflare.com
or ptbtime1.ptb.de; the servers of pool.ntp.org do not. It needs outgoing 4460/tcp.

The new file is checked with chronyd before it is used. A change restarts chrony; a clock that is
far off is set at once during the first three measurements, later only slowly.

- **Category:** System
- **Runs on:** ubuntu, debian
- **Ports:** 123/udp (NTP)
- **More:** https://chrony-project.org

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Time sources | `sources` | list | `["2.pool.ntp.org"]` | Host names or addresses, e.g. 2.pool.ntp.org, ptbtime1.ptb.de, 192.168.1.1 Required. |
| Signed time (NTS) | `nts` | bool | `false` | Only for sources that support it, not pool.ntp.org |
| Also use time servers announced by DHCP | `dhcp_sources` | bool | `true` |  |
| Networks that may ask | `allow` | list | `["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7", "fe80::/10"]` | CIDR, e.g. 192.168.1.0/24; empty = no time server, only this machine's clock |
| Keep serving without internet | `serve_offline` | bool | `true` |  |

## What it does on the machine

1. Install chrony
2. New configuration
3. Configuration checked and in place
4. Chrony running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Time server
- Clock is synchronised
- Answers the network
