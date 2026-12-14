# ☁️ Manual VPS setup

> 0.4.0 is installed from the command line; the desktop app is not in 0.4.0: see the [CLI quickstart](QUICKSTART.md).

This is the path for an existing Linux VPS, from the terminal. The guided path of
the desktop app ([`VPS-SETUP-WIZARD.md`](VPS-SETUP-WIZARD.md)) is for the
releases that have the app.

JHT does not create, bill or delete a VPS in this flow. Choose and provision
the machine with your infrastructure provider before continuing.

## Requirements

- an x64 Linux VPS with at least 4 GB of RAM;
- root access once, to create an ordinary user with `sudo`: the installer refuses
  root, and the team runs as that user, in rootless Podman (no Docker);
- SSH key authentication from your computer;
- outbound HTTPS access;
- a way to pay for the AI: an API key (OpenAI or Claude) or a ChatGPT subscription.

Use a dedicated SSH key for the server. Examples below use `192.0.2.10`, an
address reserved for documentation; replace it locally and never put the real
address in an issue, commit or shared log.

## 1. Connect and verify the host

Compare the server fingerprint with the value shown by your infrastructure
provider before accepting it, then connect with a terminal allocated:

```bash
ssh -t -i ~/.ssh/jht_vps root@192.0.2.10
```

Still as root, create the user the team runs as, give it your SSH key and leave:

```bash
adduser --gecos "" jht      # choose its password
usermod -aG sudo jht
install -d -m 700 -o jht -g jht /home/jht/.ssh
install -m 600 -o jht -g jht /root/.ssh/authorized_keys /home/jht/.ssh/authorized_keys
exit
```

Then sign in as that user, over SSH (not with `su`, which opens no user session
for Podman). Everything below is run as `jht`:

```bash
ssh -t -i ~/.ssh/jht_vps jht@192.0.2.10
```

Confirm the architecture and available memory:

```bash
uname -m
free -h
```

Continue only with `x86_64` and sufficient memory. On a VPS with less than
8 GB of RAM and less than 1 GB of active swap, the non-interactive host
preflight creates a 2 GB `/swapfile`. Treat that as an installer side effect:
inspect the helper and authorize it before running the installer, or configure
at least 1 GB of swap yourself first so the helper skips the change.

## 2. Inspect and run the installer

On the VPS:

```bash
curl -fsSL https://jobhunterteam.ai/install.sh -o install.sh
less install.sh
bash install.sh --dry-run
bash install.sh
```

The installer:

1. detects the Linux distribution;
2. sets up rootless Podman for your user, using `sudo` for the packages that are
   missing, and brings JHT's own podman-compose; it never installs Docker;
3. verifies that Podman answers;
4. downloads the Compose file, host wrapper and host preflight helper;
5. writes `~/.jht/host.env`, prepares the bind-mounted directories and may
   register the wrapper directory on `PATH`.

Node, Python, tmux and provider command-line interfaces run inside the
container, not on the VPS host.

The installer launches `jht setup` when the SSH terminal is interactive. If
it cannot, open a new login shell and run it manually:

```bash
exec bash -l
jht setup
```

## 3. Complete browser flows from your computer

`jht setup` offers optional cloud pairing and asks for the provider.
Skipping or failing cloud pairing does not block the team runtime. An API key is
typed in the setup, hidden. With a ChatGPT subscription the setup opens the sign-in itself; to
do it again:

```bash
jht login chatgpt
```

On a server without a screen you open the link on your own computer and paste in
the terminal of the server the address of its last page. Or sign in to the server
with `ssh -L 1455:127.0.0.1:1455`: the browser then comes back by itself and you
paste nothing.

Follow only the URLs and instructions printed by the current CLI; do not copy
that address, codes or credentials into chat or public logs. Telegram is optional and can be
configured later.

## 4. Verify before disconnecting

```bash
jht doctor
jht status
jht team status
jht sentinella status
jht cloud status      # optional: verify cloud sync only if you enabled it
```

- `jht doctor` must not report a blocking dependency or authentication error.
- `jht status` must show the container running.
- `jht team status` must show the configured agents.
- `jht cloud status` should confirm the VPS pairing only when optional cloud
  sync was enabled.

After the server restarts, sign in and run `jht team start`: JHT does not start
again by itself, and this starts the container and the agents. If you had stopped
the team with `jht down`, run `jht up` first. Generated files remain under `~/Documents/Job Hunter Team/`; runtime,
configuration and database remain under `~/.jht/`.

## Lifecycle and updates

```bash
jht team stop --all   # stop agents, keep the container
jht team start        # start the configured team, also after `jht team stop`
jht down              # remove the container, preserve mounted data
jht up                # recreate/start the container; the agents normally start again too, unless you stopped them with `jht team stop --all`
jht upgrade           # pull the current image and recreate as needed
```

`jht upgrade` updates the container image, the `jht` command on the host and the
Compose file together, and goes back to the previous ones when the new image does
not pass its check.

Powering off or removing a VPS is controlled by its provider, not JHT. Confirm
data retention and billing behavior with that provider before taking either
action.

## Troubleshooting

### `jht` is not found

Open a new login shell. If it is still missing, use the full wrapper path
printed by the installer (`~/.local/bin/jht`) and apply its `PATH` line.

### The installer says that root is refused

You are signed in as `root`. Sign in over SSH as the user created in step 1 and
run the installer again.

### Podman does not respond

```bash
podman info
```

Run it as the user of the team, in a session opened over SSH, then retry
`jht up`. JHT does not expose the engine's socket inside its container.

### The host was detected as local

Run the installed preflight with an explicit documentation-safe mode, then
recreate the container so Compose receives it:

```bash
~/.local/share/job-hunter-team/host-runtime/host-setup.sh --host-type=vps
jht recreate
```

### Provider login is not detected

For the ChatGPT subscription run `jht login chatgpt` again and finish the flow in
the browser. For an API key run `jht setup` again.

### The team does not start

```bash
jht doctor
jht status
jht logs --tail 200
```

Redact names, email addresses, CV/application content, machine addresses,
hostnames, account identifiers and credentials before sharing any excerpt.

## Moving a team

JHT does not move a team between hosts by itself. Whatever the path, do not run
both copies of a team after moving it. A server that runs JHT 0.3.x on Docker is
not upgraded in place: the installer stops and prints the commands for the move.

## Related

- [`QUICKSTART.md`](QUICKSTART.md) — install from the command line
- [`AI-AGENT-INTEGRATION.md`](AI-AGENT-INTEGRATION.md) — safe automation
- [`CLI-INSTALL.md`](CLI-INSTALL.md) — exact installer behavior
- [`CLI-REFERENCE.md`](CLI-REFERENCE.md) — lifecycle and operational commands
