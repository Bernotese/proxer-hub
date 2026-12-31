# Proton Mail relay

Takes mail from the servers and services of your network and sends it through your Proton Mail account.

Your servers, the NAS, Proxmox and your apps hand their mail to this machine, and it goes out through Proton Mail with your
address. Only this machine knows the access to Proton. When Proton or the internet is away, mail waits here for up to five
days. It only sends; it does not receive mail for you.

You need a paid Proton Mail plan and an address with your own domain: Proton gives SMTP tokens for those only, not for
addresses at proton.me, protonmail.com or pm.me. Make the token on the web page of Proton Mail: Settings, All settings,
IMAP/SMTP, SMTP tokens, Generate token. Choose the address you enter here. The token is shown once; the password
of your account does not work. Mail sent this way is in your folder Sent, and it is not end-to-end encrypted.

In your services enter the address of this machine as the mail server (SMTP), with port 587 or 25. Without "Services have to
log in" they need no user name and no password, and every device in the allowed networks can send mail in your name. With it
they enter the user name and password from here and STARTTLS. The certificate is the machine's own, which many
services refuse until you tell them to accept it. To avoid that, put a real one on the machine with the module
TLS certificate, enter its two files here, let that module restart postfix, and use the name in the certificate as the mail server.

A token is good for one address, so all mail is sent from it, and a message that a mail could not be delivered comes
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

Removing the module stops Postfix and deletes the token and the login. The package and mail that still waits stay.

- **Category:** Network
- **Runs on:** debian, ubuntu
- **Ports:** 25/tcp (Mail from your services), 587/tcp (Mail from your services)
- **More:** https://proton.me/support/smtp-submission

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Your address at Proton Mail | `address` | string |  | With your own domain, the one the token was made for. All mail is sent from it Required. |
| SMTP token | `token` | secret |  | From the settings of Proton Mail, not the password of your account Required. |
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
2. The login has a password
3. Certificate and key are both there
4. Postfix
5. Old configuration kept
6. Folder for the settings
7. Access to Proton Mail
8. Who may send
9. Who may send without a login
10. Sender of every mail
11. Folder for helpers
12. Sender of messages about failed mail
13. Headers of every mail
14. Mail for local accounts
15. How a login is checked
16. Login of your services
17. Login stored for Postfix
18. No login left behind
19. Configuration of Postfix
20. Port 587 open too
21. Messages about failed mail go through the helper
22. Services of Postfix see the machine's own files
23. Postfix running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Takes mail on port 25
- Takes mail on port 587
- Proton accepts the login
- Mail gets out

## Removal

What a run does to take it off a machine:

1. Postfix stopped
2. Token and login deleted
