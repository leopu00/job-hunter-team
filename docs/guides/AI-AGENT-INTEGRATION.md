# 🤖 AI agent integration

This guide is for a personal AI assistant driving the supported `jht` CLI on
the user's behalf. The native office is a separate guided path; start from the
[`QUICKSTART`](QUICKSTART.md) if the user wants the visual setup.

## Safety contract

An assistant may inspect the repository, explain commands and run read-only
checks without additional permission. It must stop and ask before it:

- installs a container runtime or changes system packages;
- creates, changes or deletes a paid VPS;
- starts or stops the team;
- excludes a position, requests a document or changes search policy;
- enables cloud sync or another external integration;
- runs a destructive recovery command.

Provider authentication belongs to the user. Never ask them to paste an OAuth
code, credential, account identifier or session token into chat. Never copy a
CV, application, raw database, configuration file, private machine address or
unredacted log into an issue or command transcript. JHT prepares documents; it
submits a form on a website only for a position the user authorised, and never on
LinkedIn. That authorisation is the user's to give: never run `jht apply request` for them.

## Before installing

Confirm all of the following with the user:

- target: this computer, a dedicated computer, or an existing VPS;
- operating system: Linux. For now 0.4.0 installs from scratch on Linux only: on a
  Mac, on Windows and inside WSL the installer stops before it changes anything.
  If the user already has Job Hunter Team there, leave it as it is: do not
  uninstall it to get 0.4.0, and do not run `jht upgrade` up to 0.3.3;
- permission to set up rootless Podman, which the installer does with `sudo`
  for what is missing (no Docker);
- a way to pay for the AI: an API key (OpenAI or Claude) or a ChatGPT subscription (see
  [`PROVIDERS.md`](../about/PROVIDERS.md));
- about 8 GB of RAM available before starting a local team for comfortable
  use. This is a measured recommendation, not a universal minimum.

Use [Choose where to run Job Hunter Team](CHOOSE-WHERE-TO-RUN.md) with the user
before selecting the target. In particular, the dedicated-PC SSH topology is
an advanced path, not a separate guided wizard.

For a new VPS, use the [manual VPS guide](VPS-SETUP.md) or let the user
provision it through the native office. This guide does not authorize an agent
to create billable infrastructure.

## Install the CLI

On Linux, download and inspect the
installer before executing it:

```bash
curl -fsSL https://jobhunterteam.ai/install.sh -o install.sh
less install.sh
bash install.sh --dry-run
bash install.sh
```

On Windows PowerShell (not open yet: in 0.4.0 this command stops and changes
nothing; it is here for the release that opens Windows):

```powershell
$f = Join-Path $env:TEMP ("jht-install-{0}.ps1" -f [guid]::NewGuid().ToString('N'))
iwr -useb https://jobhunterteam.ai/install.ps1 -OutFile $f
Get-Content $f
$published = (iwr -useb https://raw.githubusercontent.com/leopu00/job-hunter-team/master/desktop/src-tauri/installer-windows.sha256).Content.Trim()
if ((Get-FileHash $f -Algorithm SHA256).Hash -eq $published) { powershell -NoProfile -ExecutionPolicy Bypass -File $f } else { Remove-Item $f; Write-Error 'SHA-256 does not match: stop, do not run it' }
```

The published SHA-256 of the installer is the one in
[`desktop/src-tauri/installer-windows.sha256`](https://raw.githubusercontent.com/leopu00/job-hunter-team/master/desktop/src-tauri/installer-windows.sha256);
the command compares it with the SHA-256 of the file you downloaded and runs the
file only when they are equal. **If they differ, stop**: do not run the file
(the command deletes it), and tell us. Do not pipe the download into `iex` or
compile it in memory: in our tests Microsoft Defender has blocked that scheme
as malicious content, whatever the script was. `-ExecutionPolicy Bypass` applies to that one
PowerShell process only, because Windows clients refuse scripts by default; it
does not change Defender.

In that release the Windows installer runs the team in Podman inside WSL: it installs the
Podman CLI and the Compose provider through winget when they are missing, and
Docker Desktop is not needed. WSL must already be enabled; the installer does
not enable it. **winget is a requirement** (it comes with "App Installer": on
Windows 10 install it from the Microsoft Store,
<https://apps.microsoft.com/detail/9nblggh4nns1>, or the official link
<https://aka.ms/getwinget>). Without winget, and without a Podman already
installed, the installer stops before writing anything and says so; install App
Installer and run the same command again. On
Linux, the installer can prepare a supported runtime after user
confirmation.

The container path downloads the Compose file, host wrapper and, on
macOS/Linux, the host preflight helper. It creates `~/.jht/host.env` and may
register the wrapper directory on `PATH`. It does not install the native
office. See [`CLI-INSTALL.md`](CLI-INSTALL.md) for the exact file layout and
flags.

## Complete first setup

The installer starts the setup wizard when it has an interactive terminal. If
it did not, run:

```bash
jht setup
```

The assistant may narrate the choices, but the user gives the access to the AI:

- with an API key, the user types it in the wizard, hidden: never ask for it in
  the chat;
- with a ChatGPT subscription, the wizard itself gives the link of the sign-in
  and waits for the user's browser. To do it again: `jht login chatgpt`.

The wizard then starts the team. On a VPS it also offers the cloud pairing,
which can be skipped. Telegram remains optional.

## Verification gate

Do not report setup complete until these checks succeed:

```bash
jht doctor
jht status
jht team status
jht sentinella status
```

`jht status` describes the container. `jht team status` describes the agent
processes. If cloud sync was enabled, also run `jht cloud status`.

## Machine-readable inspection

Prefer supported JSON output instead of scraping formatted tables:

```bash
jht positions list --json
jht positions show 42 --json
jht coordinator show --json
```

`jht coordinator show --json` reports the working mode **in force**, not the one
written on disk: an expired mode reads `search` in `effective_mode` while `mode`
still says what the file says. Report the first one — the team is already
following it.

Not every command has a JSON mode. If a command does not advertise `--json`
in its help, show its output to the user instead of inventing a parser.

## User decisions remain user decisions

Explain the effect and ask before running commands such as:

```bash
jht positions exclude 42 --reason not_interested
jht positions restore 42
jht positions request-cv 42
jht coordinator set-mode saving --until 2026-08-15T18:00:00Z
jht team stop --all
```

The working mode governs what the team does all day, so it is the user's call —
and if you set one, give it an end (`--until`): a mode with no exit condition
lasts by inertia, and `saving` left running discards a whole budget cycle
instead of conserving it. See
[`CLI-REFERENCE.md`](CLI-REFERENCE.md#working-mode).

Starting, stopping and inspecting the container use the host wrapper:

```bash
jht status
jht logs --tail 200
jht down
jht up
```

Never paste these logs directly into a public issue. Follow the redaction
rules in [`BETA.md`](BETA.md) and use the office diagnostics preview when it is
available.

## Recovery

- If the wrapper is missing from `PATH`, open a new login shell or follow the
  fallback printed by the installer.
- If setup was interrupted, run `jht setup` again and follow the current
  prompts.
- If provider authentication is missing, run `jht login chatgpt` for the ChatGPT
  subscription, or `jht setup` again for an API key.
- If the container does not start, use `jht status`, then
  `jht logs --tail 200`.
- If installation files may be stale, download and inspect the installer
  again before rerunning it.

## Related

- [`QUICKSTART.md`](QUICKSTART.md) — all supported entry paths
- [`CLI-INSTALL.md`](CLI-INSTALL.md) — installer behavior and limitations
- [`CLI-REFERENCE.md`](CLI-REFERENCE.md) — command reference
- [`VPS-SETUP.md`](VPS-SETUP.md) — current manual VPS path
- [`SECURITY.md`](../../SECURITY.md) — private vulnerability reporting
