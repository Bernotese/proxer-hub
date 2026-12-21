# TLS certificate

Puts a certificate from the secret store on the machine and reloads the services that use it.

Writes the certificate, its chain and the private key from one entry of the secret store (kind
certificate, e.g. the one Proxer keeps current under Certificates) to the paths you choose. Give
the three parts as references to the same entry: ${secret:certs/web} for the certificate,
${secret:certs/web#private_key} for the key and ${secret:certs/web#chain} for the chain.

Only a file that changed triggers the reload, so the module can run as often as you like; after a
renewal the next run replaces the files and reloads once. Services in "reload" get
systemctl try-reload-or-restart, those in "restart" systemctl try-restart (both leave a stopped
service stopped). A service that is not installed yet, as on the first run of a new machine, is
skipped with a message. A command of your own runs last. The private key is readable by its owner only
(0600); pick 0640 and a group when a service that does not run as root reads it. Owner and group
must exist on the machine. Missing folders are created (root, 0755); existing ones are left alone.

- **Category:** Security
- **Runs on:** ubuntu, debian

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Certificate | `certificate` | secret |  | The entry's value, e.g. ${secret:certs/web} Required. |
| Private key | `private_key` | secret |  | The entry's field private_key, e.g. ${secret:certs/web#private_key} Required. |
| Chain (intermediate certificates) | `chain` | secret |  | The entry's field chain, e.g. ${secret:certs/web#chain}; needed for the full chain file |
| Full chain file | `fullchain_path` | string | `"/etc/ssl/proxer/fullchain.pem"` | Certificate followed by the chain: what nginx, HAProxy and most servers want. Empty = not written |
| Private key file | `key_path` | string | `"/etc/ssl/proxer/privkey.pem"` |  |
| Certificate file (optional) | `cert_path` | string |  | Only the certificate, e.g. for Apache's SSLCertificateFile. Empty = not written |
| Chain file (optional) | `chain_path` | string |  | Only the chain. Empty = not written |
| Owner | `owner` | string | `"root"` |  |
| Group | `group` | string | `"root"` | e.g. ssl-cert, or the group of the service |
| Mode of the private key | `key_mode` | choice: 0600, 0640, 0400, 0440 | `"0600"` | 0640 or 0440 let the group read it |
| Mode of the certificate files | `cert_mode` | choice: 0644, 0640, 0600 | `"0644"` |  |
| Services to reload when a file changed | `reload` | list |  | e.g. nginx, haproxy |
| Services to restart when a file changed | `restart` | list |  | e.g. postfix |
| Command to run when a file changed (optional) | `command` | string |  | Runs after the services, as root, e.g. docker compose -f /opt/app/compose.yaml restart proxy |

## What it does on the machine

1. Folders
2. Private key
3. Full chain
4. Certificate
5. Chain
