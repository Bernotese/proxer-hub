# Proton Mail relay

Takes mail from the servers and services of your network and sends it through your Proton Mail account.

Your servers, the NAS, Proxmox and your apps hand their mail to this machine, and it goes out through Proton Mail with your
address. Only this machine knows the access to Proton. When Proton or the internet is away, mail waits here for up to five
days. It only sends; it does not receive mail for you.

There are two ways to Proton Mail, and both need a paid plan.

"token" is the simple one, for an address with your own domain: Proton gives SMTP tokens for those only. Make the token
on the web page of Proton Mail: Settings, All settings, IMAP/SMTP, SMTP tokens, Generate token. Choose the address you
enter here. The token is shown once; the password of your account does not work. Mail sent this way is not end-to-end
encrypted.

"bridge" works with every address, also at proton.me, protonmail.com and pm.me. It installs Proton Mail Bridge on this
machine. The first run ends with the message that nobody is logged in yet. Then log in once: open a terminal on the
machine as root, run proton-bridge-login and follow it. Until then mail waits here. Proxer never sees the password of
your account. Whoever is root on this machine, or has a backup of it, can read your mailbox, though, because Bridge is made for mail programs: it also fetches a copy of all your mail, encrypted, into
/var/lib/proton-bridge. So give the machine disk space for your mailbox and about 2 GB of memory. Bridge runs on
amd64 only and updates itself; it starts anew once a week for that. Leave its SMTP port at 1025. With several accounts
in Bridge the first one is used.

In your services enter the address of this machine as the mail server (SMTP), with port 587 or 25. Without "Services have to
log in" they need no user name and no password, and every device in the allowed networks can send mail in your name. With it
they enter the user name and password from here and STARTTLS. The certificate is the machine's own, which many
services refuse until you tell them to accept it. To avoid that, put a real one on the machine with the module
TLS certificate, enter its two files here, let that module restart postfix, and use the name in the certificate as the mail server.

All mail is sent from your address, because Proton takes no other, and a message that a mail could not be delivered comes
there too. The name a service gives itself stays, and one without a name gets one from its old address: "root at
web01.lab". Lines about the way through your network are taken out.
Mail to an account of a server, such as root@web01.lab, goes to "Mail for root and other local accounts".

Never open port 25 or 587 of this machine to the internet. With the firewall module, allow 25/tcp and 587/tcp.

To try it, run this on the machine: printf 'Subject: Test\n\nIt works\n' | sendmail you@example.org
"mailq" shows what waits and why, "journalctl -t postfix/smtp" what Proton answered. The check "Proton accepts the
login" can only speak after the first mail. "Mails per hour" keeps a service that runs wild from sending thousands of
mails in your name.

The module installs Postfix and writes its configuration, on a machine that already sends mail too. The old
main.cf is kept as /etc/postfix/main.cf.before-proxer. Do not use it on a mail server or on a Proxmox host; a small container of
its own is the best place.

Removing the module stops Postfix and Bridge and deletes the token, the login and Bridge's copy of the mailbox; the mailbox at
Proton is not touched. The packages and mail that still waits stay.

- **Category:** Network
- **Runs on:** debian, ubuntu
- **Ports:** 25/tcp (Mail from your services), 587/tcp (Mail from your services)
- **More:** https://proton.me/support/smtp-submission

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Way to Proton Mail | `via` | choice: token, bridge | `"token"` | token = with an SMTP token, only for addresses with your own domain. bridge = with Proton Mail Bridge on this machine, for every address |
| Your address at Proton Mail | `address` | string |  | The one the token was made for, or with Bridge any address of your account. All mail is sent from it Required. |
| SMTP token | `token` | secret |  | Only for the way with a token. From the settings of Proton Mail, not the password of your account |
| Networks that may send | `networks` | list | `["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7", "fe80::/10"]` | CIDR, e.g. 192.168.1.0/24. Everybody else is refused, also with a login Required. |
| Services have to log in | `login` | bool | `false` | Off = every device in these networks can send |
| User name | `login_user` | string | `"homelab"` | Only with the login |
| Password | `login_password` | secret |  | Only with the login; not the token |
| May send without the login | `login_exempt` | list |  | Addresses or networks of devices that cannot log in, e.g. 192.168.1.20 |
| Allow the login without encryption | `login_unencrypted` | bool | `false` | For devices without STARTTLS. The password can then be read in the network |
| Certificate file (optional) | `cert_file` | string |  | With its chain. Empty = the machine's own certificate |
| Private key file (optional) | `key_file` | string |  |  |
| Mail for root and other local accounts | `local_mail_to` | string |  | Empty = your address at Proton Mail |
| Domains of your network | `local_domains` | list | `["lab", "lan", "local", "home", "internal", "localdomain", "home.arpa"]` | Mail to an address that ends in one of them is mail for a local account. So is one without a dot, such as root@web01 |
| Mails per hour | `hourly_limit` | int | `100` | For each device; more is refused for the time being. 0 = no limit |
| Mail server of Proton | `server` | string | `"smtp.protonmail.ch"` | Leave it, unless Proton names another one |
| Port of the mail server | `server_port` | int | `587` |  |

## What it does on the machine

1. The address has a domain of its own
2. The token is there
3. Bridge can run here
4. The login has a password
5. Certificate and key are both there
6. Postfix
7. Old configuration kept
8. Folder for the settings
9. Access to Proton Mail
10. No token left behind
11. Which answers of Bridge are final
12. What Bridge needs
13. Proton Mail Bridge
14. Account Bridge runs as
15. Folder of Bridge
16. Bridge has a place for its key
17. Program for the login at Proton
18. Service of Bridge
19. Bridge running
20. Bridge stopped
21. Who may send
22. Who may send without a login
23. Sender of every mail
24. Folder for helpers
25. Sender of messages about failed mail
26. Headers of every mail
27. Mail for local accounts
28. How a login is checked
29. Login of your services
30. Login stored for Postfix
31. No login left behind
32. Configuration of Postfix
33. Port 587 open too
34. Messages about failed mail go through the helper
35. Services of Postfix see the machine's own files
36. Postfix running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Takes mail on port 25
- Takes mail on port 587
- Proton Mail Bridge
- Bridge is logged in
- Proton accepts the login
- The address belongs to the account
- Mail gets out

## Removal

What a run does to take it off a machine:

1. Postfix stopped
2. Token and login deleted
3. Bridge stopped
4. Service and login program of Bridge
5. Login of Bridge and its copy of the mailbox deleted
