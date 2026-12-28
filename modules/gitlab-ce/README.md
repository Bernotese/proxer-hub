# GitLab CE

GitLab Community Edition from GitLab's own repository - git, issues, merge requests, CI/CD and an optional container registry.

Made for a machine of its own. The first run downloads about 1 GB, needs 10 GB of free disk and takes 5 to 15 minutes.
GitLab recommends 16 GB of memory, 8 GB are fine for a few people. Below 12 GB the module turns on GitLab's settings
for small machines (no built-in monitoring, no agent for Kubernetes); with them 4 GB are the least it accepts.

The first login is root. Without a password of your own GitLab makes one up: "sudo cat /etc/gitlab/initial_root_password"
on the machine shows it. GitLab deletes that file after a day, so change the password at the first login.
The password here counts for the first run only, later you change it in GitLab.

Address: empty means http:// and the machine's address. With an https:// address and no certificate files, GitLab
expects a reverse proxy in front that does HTTPS (Proxer's proxy host with a certificate): it then answers in plain HTTP on
the port below. Enter the proxy's IP address under "Trusted proxies", so that GitLab sees who really connects. With
certificate files (module ssl, with "gitlab-ctl hup nginx" as its command) GitLab does HTTPS itself.

The settings are in /etc/gitlab/proxer.rb, which the last line of /etc/gitlab/gitlab.rb loads. What you write into
gitlab.rb above that line stays; the module only wins where both set the same. On a machine that already has a GitLab,
enter its address here. git over SSH uses the machine's own SSH server,
as the user git: if the module ssh limits who may log in, add git there.

Updates come through the Updates page like all packages and take GitLab offline for some minutes. GitLab must not skip certain
versions (19.2, 19.5, 19.8, 19.11, ...) and has to finish its background migrations in between. The module tells apt
which versions are next, so after a long break it takes several updates, one after the other. When GitLab stays on an
old version, look at Admin, Monitoring, Background migrations. Every update dumps the database first, to
/var/opt/gitlab/backups.

Backup: a backup of the whole machine has everything. With GitLab's own "gitlab-backup create" also save
/etc/gitlab/gitlab-secrets.json and /etc/gitlab/gitlab.rb: they are not in it, and without the secrets file the
passwords, tokens and CI variables in the database are lost.

Removing the module takes GitLab off the machine and keeps all data in /var/opt/gitlab and /etc/gitlab; adding it again
brings everything back. For a runner on the same machine add the modules docker and gitlab-runner, or install the app GitLab, which
brings all three.

- **Category:** Development
- **Runs on:** ubuntu, debian
- **Ports:** 80/tcp (Web and git over HTTP), 443/tcp (HTTPS with an own certificate), 5050/tcp (Container registry, when switched on)
- **More:** https://docs.gitlab.com/install/package/

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Address | `external_url` | string |  | What people type into the browser. Empty = http:// and the machine's address |
| Port behind the reverse proxy | `http_port` | int | `80` | Only with an https:// address and no certificate files. Not 8080, GitLab uses it itself |
| Trusted proxies | `trusted_proxies` | list |  | IP address of the reverse proxy |
| Certificate file | `certificate` | string |  | Only when GitLab does HTTPS itself, e.g. written by the module ssl |
| Private key file | `certificate_key` | string |  |  |
| Password of root | `root_password` | secret |  | For the first run only, at least 8 characters. Empty = GitLab makes one up (see the notes) |
| Mail address of root | `root_email` | string |  | For the first run only |
| Visitors may create an account | `sign_up` | bool | `false` |  |
| SSH port in the addresses of repositories | `ssh_port` | int | `0` | 0 = the SSH port of the machine; change it when a router forwards another one |
| Host in the SSH addresses of repositories | `ssh_host` | string |  | Empty = the name in the address. machine = this machine's IP address, for a reverse proxy that does not forward SSH |
| Address of the container registry | `registry_url` | string |  | Empty = off. Docker only accepts https:// without further settings |
| Port of the registry behind the reverse proxy | `registry_port` | int | `5050` |  |
| Use of memory | `memory` | choice: auto, small, full | `"auto"` | small = GitLab's settings for small machines, auto = small below 12 GB |
| More settings | `extra_config` | text |  | Lines for gitlab.rb |

## What it does on the machine

1. Enough memory
2. Enough disk space
3. A GitLab that is there already is new enough
4. Certificate and private key go together
5. Ports are not taken by GitLab itself
6. Password of root is long enough
7. Prerequisites
8. GitLab has packages for this system
9. No second entry from GitLab's install script
10. GitLab repository
11. Script for the upgrade path
12. Upgrade path is kept up to date
13. Version for the data that are there
14. Download
15. GitLab
16. Settings
17. Settings are loaded
18. Password of root is not a common one
19. Service manager of an earlier installation
20. Settings applied
21. GitLab running
22. Upgrade path
23. Address for programs on this machine
24. Whether visitors may create an account

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Web page
- Background jobs

## Removal

What a run does to take it off a machine:

1. GitLab stopped
2. GitLab (data stay in /var/opt/gitlab, settings and keys in /etc/gitlab)
3. Settings are not loaded any more
4. Files of the module
