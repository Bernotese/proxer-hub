# Zsh

Zsh with autosuggestions, syntax highlighting, a fast git-aware prompt and sane defaults for every user.

Installs zsh, zsh-autosuggestions and zsh-syntax-highlighting (and fzf if wanted) and writes one
system-wide configuration, /etc/zsh/zshrc.proxer, which /etc/zsh/zshrc loads for every
interactive zsh. Users keep their own ~/.zshrc on top of it; set PROXER_ZSH=off in ~/.zshenv to
skip it (e.g. with oh-my-zsh).

The prompt is pure zsh (no plugins, no external commands per prompt): user@host (red for root),
the directory, the git branch (read from .git/HEAD, no git call), the exit code of a failed command and the duration of slow commands. Styles:
proxer (two lines), minimal (one line) and classic (user@host:dir$). Starship replaces the prompt
when turned on (installed to /usr/local/bin from starship.rs).

The users listed get zsh as their login shell (empty = the machine's user). Proxer's own SSH
commands do not read zshrc, so this never affects how Proxer configures the machine. Good for
the baseline: Modules → Baseline → add zsh.

- **Category:** System
- **Runs on:** ubuntu, debian

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Users with zsh as login shell | `users` | list |  | Empty = the machine's user |
| Prompt style | `prompt` | choice: proxer, minimal, classic | `"proxer"` |  |
| fzf: fuzzy history search (Ctrl-R) and file picker (Ctrl-T) | `fzf` | bool | `true` |  |
| Starship prompt instead (downloads starship) | `starship` | bool | `false` |  |
| History lines kept | `history_size` | int | `50000` |  |
| Handy aliases (ll, la, .., grep/ip colours, ...) | `aliases` | bool | `true` |  |
| Extra aliases | `extra_aliases` | text |  | One per line: name=command |
| Extra zsh lines | `extra` | text |  | Appended to the system-wide configuration |

## What it does on the machine

1. Install zsh and plugins
2. System-wide configuration
3. Loaded by /etc/zsh/zshrc
4. New users get no setup wizard
5. Starship
6. Login shell
7. No setup wizard for these users
