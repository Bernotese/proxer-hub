# QEMU guest agent

The guest agent Proxmox uses to read addresses and shut the machine down cleanly.

Installs and starts qemu-guest-agent on a VM. Proxer reads the machine's addresses through it, and
Proxmox uses it for a clean shutdown and for consistent snapshots. On a physical host the module
does nothing.

On guests that build their initramfs with dracut (Ubuntu 26.04 and later) it also takes networking
out of the initramfs: otherwise the initramfs takes a DHCP lease before cloud-init runs, and a static
address no longer applies after a kernel update. That takes effect at the next boot.

It is part of the set "Base setup" (`base`), which the
setup at the first login puts into the baseline (Modules → Baseline), so every VM gets it before its own modules.

- **Category:** System
- **Runs on:** ubuntu, debian
- **More:** https://pve.proxmox.com/wiki/Qemu-guest-agent

## What it does on the machine

1. Guest agent
2. Guest agent running
3. No networking in the initramfs (dracut, Ubuntu 26.04+)

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Guest agent
