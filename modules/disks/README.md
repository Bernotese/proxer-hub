# Disks and file systems

Partitions, formats and mounts the data disks of a VM as its disk layout says (tab Basics of the machine).

The layout itself is part of the machine, not of this module: its data disks with their
partitions, file systems and mount points (tab Basics → Data disks; the default for new machines is
under Settings → Defaults for new machines). Rolling out adds the disks on Proxmox, this module sets them up on
the guest: a GPT partition table, the partitions in the order of the layout, ext4, xfs or swap, an
/etc/fstab entry by UUID and the mount. It has no inputs.

It only ever adds. A disk is only partitioned when it is empty, a partition that holds a file
system is never formatted again, and nothing is deleted when you take a partition or a disk out of
the layout. What can change later: a disk can grow (never shrink), a partition that takes "the rest
of the disk" then grows with it together with its file system, new partitions can be added at the
end while there is space, and mount options can change.

A mount point that already has content on the boot disk (e.g. /var/log or /home) is moved: the
content is copied onto the new file system before it is mounted. Programs with open files there
keep the old place until they restart, so the machine then asks for a reboot (Updates page).
For /var/lib/docker put this module before Docker starts: it runs first by itself (order 0).

The boot disk is not handled here: it keeps the partitions of its image, and its root file system
grows with the disk size of the machine. On a physical host and on a machine without data disks
the module does nothing. It is part of the set "Base setup" (`base`),
which the setup at the first login puts into the baseline (Modules → Baseline).

- **Category:** System
- **Runs on:** ubuntu, debian

## What it does on the machine

1. Tools
2. Helper script
3. Partition table
4. Partition
5. Last partition grows with the disk
6. File system
7. Mounted
8. File system fills its partition
