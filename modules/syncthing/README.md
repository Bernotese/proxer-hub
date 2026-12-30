# Syncthing

Keeps folders in step between this machine and your other devices, without a cloud.

Syncthing runs as the account you name here, reads and writes the folders as that account, and starts with the machine.
A folder that does not exist yet is made the first time. A folder that is there has to belong to the account.

Connect a device in two steps. First install Syncthing on it (https://syncthing.net/downloads), copy its device ID
(Actions, Show ID) and enter it here. After the run, add this machine on the device: its ID is in the output of the
step "Folders, devices and settings", or run "sudo -u ACCOUNT syncthing device-id" on the machine. Then the
device offers you the folders. A device you enter here can read, change and delete everything in them.

Two machines with this module: enter the folder on one of them only. Leave it empty on the other, and accept there what the first
one offers, on the page of Syncthing.

Synchronising is not a backup: what is deleted on one device goes on all of them.

For the notes of Proxer in Obsidian: enter the owner of the vault as the account and the folder of the vault, and
open the folder on your devices as a vault. The window layout of Obsidian stays out of it, because
every device changes that all the time.

Only what you enter here is set. What else you set on the page of Syncthing stays, further devices and folders
too. A device or folder you take off a list here is taken out of Syncthing when this module had added it. The files
stay everywhere. Statistics and crash reports to its makers are answered with no, unless you have answered already.

The page of Syncthing is on port 8384 and answers only on the machine itself: "ssh -L 9090:127.0.0.1:8384 HOST", then
http://localhost:9090. Without a password every account of this machine can use it there. In your network it is
open only with a password.

With the firewall module, allow 22000/tcp, 22000/udp and 21027/udp, and 8384/tcp for the page in your network. "Find
devices over the internet" needs no open port on the router: servers of the Syncthing project tell the devices where they are and pass on
encrypted data when nothing else works. Off, devices find each other in the same network only.

One Syncthing on each machine. For another account remove the module first, then add it again.

Updates come with the package updates of the machine, from the repository of Syncthing.

Removing the module ends the service. The folders, the settings and the key in the home of the account, and the package stay;
installed again, everything is as before.

- **Category:** Storage
- **Runs on:** ubuntu, debian
- **Ports:** 22000/tcp (Synchronisation), 22000/udp (Synchronisation), 21027/udp (Finding devices in the network), 8384/tcp (Web page)
- **More:** https://syncthing.net

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Account | `user` | string |  | Owner of the folders. It has to exist, and root is refused. Required. |
| Folders | `folders` | list |  | Full paths, one per line. Every device below gets all of them. Empty = take what a device offers, on the page of Syncthing |
| Devices | `devices` | list |  | One per line: phone=ABCDEFG-... with the device ID Syncthing shows there. Empty = add them later |
| Find devices over the internet | `internet` | bool | `true` | Off = only in the same network |
| Stays out | `ignore` | list | `["(?d).DS_Store", ".obsidian/workspace.json", ".obsidian/workspace-mobile.json"]` | Patterns of .stignore. They are added to it on this machine only; taken off here, a pattern stays in the file |
| Web page in the network | `web_on_network` | bool | `false` | Off = only on the machine itself. On needs a password |
| Port of the web page | `web_port` | int | `8384` |  |
| User name of the web page | `web_user` | string | `"admin"` |  |
| Password of the web page | `web_password` | secret |  | Up to 72 bytes. A new value is set with the next run |

## What it does on the machine

1. The web page has a password before the network reaches it
2. The account exists
3. Repository of Syncthing
4. Syncthing
5. Helper of this module
6. No other Syncthing runs here
7. Key of this machine
8. Syncthing running
9. Folders, devices and settings

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Syncthing
- Syncthing answers
- Devices can connect

## Removal

What a run does to take it off a machine:

1. Service ended
2. Helper of this module
