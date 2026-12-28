# GitLab

Git, issues, merge requests and CI/CD on a machine of its own, with a runner that registers itself.

Log in as root. Proxer generates the password before the installation: it is in the secret store under
`inputs/_app.<app>/root_password`. It counts for the first run only. Later you change it in GitLab, and the entry in the
secret store keeps the old one.

Give GitLab a machine of its own with 8 GB of memory (4 GB are the least it accepts) and 40 GB of disk. The first run
downloads about 1 GB and takes 10 to 20 minutes. GitLab answers on port 80 of the machine, so nothing else may use that port.

With a DNS name, a proxy and a certificate people use https://, and the proxy talks to port 80 of the machine. Enter the
proxy's IP address under "Trusted proxies", or GitLab takes the proxy for the visitor. A proxy does not forward SSH,
so with a DNS name the SSH addresses of the repositories (git@...) have the machine's own IP address. When the
name reaches the machine for SSH too, enter it under "Host for git over SSH".

The runner takes the CI/CD jobs of all projects and runs each in a fresh Docker container on this machine. Whoever may
push to a project can run commands there, separated from GitLab only by the container.

Mail, the container registry and everything else GitLab can do is set in /etc/gitlab/gitlab.rb on the machine, above
the last line, followed by "sudo gitlab-ctl reconfigure". Proxer leaves these lines alone. GitLab sends no mail before that.

Backup: a backup of the whole machine has everything. GitLab's own "gitlab-backup create" leaves out
/etc/gitlab/gitlab-secrets.json and /etc/gitlab/gitlab.rb; save them too.

Removing the app takes GitLab and the runner off the machine. Repositories, database and settings stay in
/var/opt/gitlab and /etc/gitlab, Docker stays as well. An app with the same id brings everything back.

If the modules gitlab-ce and gitlab-runner are in your workspace already, update them on the Hub view first. If
the machine has them in its own module list, Proxer 0.25.0 and newer can make them part of the app. Older versions
cannot set up the app there.

- **Category:** Development
- **Modules:** [docker](../../modules/docker), [gitlab-ce](../../modules/gitlab-ce), [gitlab-runner](../../modules/gitlab-runner)
- **Machine:** 4 cores, 8 GB of memory, 40 GB disk
- **More:** https://docs.gitlab.com

## Questions

| Question | Key | Type | Default | Notes |
|---|---|---|---|---|
| Mail address of root | `root_email` | string |  | For the first run only, later you change it in GitLab |
| Visitors may create an account | `sign_up` | bool | `false` |  |
| Trusted proxies | `trusted_proxies` | list |  | IP address of the reverse proxy, when GitLab gets a DNS name with one |
| Host for git over SSH | `ssh_host` | string |  | Name or IP address in the SSH addresses of repositories. Empty = the machine's IP address |
| CI/CD jobs at the same time | `ci_jobs` | int | `2` | They share memory and disk with GitLab |
| CI/CD jobs may build container images | `ci_privileged` | bool | `false` | Privileged containers, for docker-in-docker. Gives everybody who can push full control over this machine |
