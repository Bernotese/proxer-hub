# GitLab Runner

Runs the CI/CD jobs of a GitLab - in Docker containers or a shell. Next to the module gitlab-ce it registers itself.

With the module gitlab-ce on the same machine there is nothing to fill in: the module creates an instance runner in that
GitLab, for all projects, and connects it. If you delete the runner in GitLab, the next run creates a new one.

For a GitLab elsewhere (your own or gitlab.com) create a runner there first: Admin, CI/CD, Runners for all projects, or
Settings, CI/CD, Runners of a group or project. Enter GitLab's address and the token it shows (glrt-...). Description, tags and
whether it takes jobs without a tag are set in GitLab then. The old registration tokens do not work.

Executor docker needs the module docker on this machine. Every job gets a fresh container. The jobs have to reach
GitLab: next to gitlab-ce they use the machine's own address, without DNS or the reverse proxy (only when GitLab does
HTTPS itself they need its name, because of the certificate). For a name your DNS does not know, use "Extra hosts". When GitLab has a certificate of your own CA, enter its file under "CA certificate".

Security: whoever may push to a project can run commands here. A runner on GitLab's own machine is convenient, but jobs are only
separated from GitLab by the container, and they share its memory and disk. For people you do not fully trust use a
machine of its own. The shell executor runs jobs directly on the machine, as the user gitlab-runner, with no
separation at all. "Privileged containers" is needed to build images with docker-in-docker, and gives every job full control
over the machine, so leave it off unless you trust everybody who can push.

The module writes /etc/gitlab-runner/config.toml. If there is a runner in it that Proxer did not set up, it stops and
changes nothing. When GitLab is set to let runner tokens expire, a run after that date is needed. Docker keeps images and caches of jobs: "docker system prune" frees the disk.

Removing the module deletes the runner it created in GitLab (with a token from elsewhere only this machine's entry; delete
the runner there yourself) and takes the program off. Docker, caches and /home/gitlab-runner stay.

- **Category:** Development
- **Runs on:** ubuntu, debian
- **More:** https://docs.gitlab.com/runner/

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Address of GitLab | `url` | string |  | Empty = the GitLab on this machine (module gitlab-ce). http:// sends the token unencrypted |
| Runner authentication token | `token` | secret |  | glrt-..., from the GitLab at this address. Empty = the GitLab on this machine |
| Name | `name` | string |  | Empty = the machine's name |
| Tags | `tags` | list |  | Only for the GitLab on this machine |
| Takes jobs without a tag | `run_untagged` | bool | `true` | Only for the GitLab on this machine |
| Executor | `executor` | choice: docker, shell | `"docker"` |  |
| Image for jobs that name none | `image` | string | `"debian:13-slim"` |  |
| Jobs at the same time | `concurrent` | int | `2` |  |
| Privileged containers | `privileged` | bool | `false` | For docker-in-docker. Gives jobs full control over this machine |
| More volumes for the jobs | `volumes` | list |  |  |
| Extra hosts | `extra_hosts` | list |  | name:address, for names your DNS does not know |
| CA certificate | `ca_file` | string |  | File on this machine, when GitLab's certificate is not publicly trusted |

## What it does on the machine

1. GitLab and token
2. Token is a runner authentication token
3. Docker for the jobs
4. Prerequisites
5. No second entry from GitLab's install script
6. GitLab Runner repository
7. GitLab Runner
8. Folder for the module
9. Runner in GitLab
10. Settings of the runner
11. Setup script
12. Runner is running
13. Connected with GitLab

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Runner
- GitLab knows the runner

## Removal

What a run does to take it off a machine:

1. Runner signed off
2. GitLab Runner
3. Files of the module
