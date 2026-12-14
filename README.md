<p align="center">
  <img src="assets/banner.png" alt="Job Hunter Team — Your AI-Powered Job Search Team" width="100%" />
</p>

<h1 align="center">Job Hunter Team</h1>

<p align="center">
  <strong>Your AI agent team that hunts jobs for you.</strong><br/>
  From position discovery to tailored CVs and cover letters.
</p>

<p align="center">
  <a href="https://github.com/leopu00/job-hunter-team/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/leopu00/job-hunter-team/ci.yml?branch=master&label=CI" alt="CI" /></a>
  <a href="https://github.com/leopu00/job-hunter-team/actions/workflows/test.yml"><img src="https://img.shields.io/github/actions/workflow/status/leopu00/job-hunter-team/test.yml?branch=master&label=tests" alt="Tests" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT" /></a>
  <a href="https://github.com/leopu00/job-hunter-team/stargazers"><img src="https://img.shields.io/github/stars/leopu00/job-hunter-team?style=social" alt="GitHub Stars" /></a>
  <a href="https://github.com/leopu00/job-hunter-team/commits/master"><img src="https://img.shields.io/github/last-commit/leopu00/job-hunter-team" alt="Last Commit" /></a>
</p>

<p align="center">
  <a href="#the-rules">The rules</a> ·
  <a href="#hard-questions">Hard questions</a> ·
  <a href="#demo">Demo</a> ·
  <a href="#the-team">The Team</a> ·
  <a href="#install">Install</a> ·
  <a href="docs/about/STORY.md">Story</a> ·
  <a href="docs/about/RESULTS.md">Results</a> ·
  <a href="docs/guides/QUICKSTART.md">Quickstart</a> ·
  <a href="docs/about/ROADMAP.md">Roadmap</a> ·
  <a href="https://jobhunterteam.ai">Website</a>
</p>

---

Job hunting is a second job on top of your job: scanning boards daily, qualifying listings, tailoring every application. JHT hands that grind to a team of AI agents running around the clock — Scout finds positions, Analyst verifies them, Scorer ranks them against your profile; for the ones you pick, Writer prepares tailored documents and Critic blind-reviews them — orchestrated by a **Captain**.

Everything runs **in your container** — on your Linux computer or on your VPS, with your profile, your data and your provider account. JHT itself is **free (MIT)**; the agents run on a provider you pay for: in 0.4.0, **OpenAI or Claude (Anthropic) with an API key, or OpenAI with a ChatGPT subscription**, on the Pi harness (GLM and Kimi are paused) — see [Install](#install). A local model can currently shadow or replace the Scorer only.

I built JHT for my own job hunt — ~200 offers analyzed, ~20 tailored applications, **5 interview invites in a few weeks** ([story](docs/about/STORY.md)). Then I rebuilt it as open source. On the public stack, a Codex team ran **one month unattended**: 658 positions found, 520 scored, 307 strong matches, weekly budget self-managed at 99–100% ([results](docs/about/RESULTS.md)).

## The rules

- **Your yes before an application form is sent.** Sending is off until you turn it on (`applications.auto_apply.enabled` in `~/.jht/jht.config.json`), and then JHT submits a form on a website only for a position you authorised yourself, one position at a time (`jht apply request <id>`). A yes given on the website sends nothing in this version: give it on Telegram or in the terminal. The agents cannot give that yes: it is recorded by a separate broker service that they cannot write to, and the apply flow checks it in code. After your yes the flow fills in the form and sends it without asking a second time; when it cannot answer a question from what you gave it, it asks you.
- **The limit of that check.** It is in JHT's own apply flow. The agents also have a shell, a browser and the network in their container, and that they apply only through that flow is an instruction, not a technical barrier: a model that goes wrong, or a web page written to manipulate it, could send something without your yes.
- **No second send after an unclear outcome.** When JHT cannot tell whether an application went out, it does not send it again, not even with a new yes, and asks you to check. The one exception is Greenhouse, when the site shows its code screen and no code was typed: there the application was not sent, and a new yes sends it again. If the address of the vacancy changes, the yes you gave no longer holds. All this is per installation: two computers with the same profile, or an old backup put back, each keep their own record of what was sent and of the daily limit, and can send the same application twice.
- **A daily limit: 10 applications by default.** When it is reached, the other applications you authorised stay authorised and wait for the next day, which starts at midnight in your time zone. To change it, set `applications.auto_apply.max_per_day` in `~/.jht/jht.config.json` to another positive number, or to `null` for no limit ([details](docs/guides/CLI-REFERENCE.md#daily-limit-of-automatic-applications)).
- **Your data stays on your machine** — the computer or VPS you run JHT on: profile, documents and database are local files. What leaves it: what the agents send to the AI provider you chose (your profile and CV included), what goes into an application you authorised, the ordinary web requests of the installer and of the agents, and — only if you connect them — Telegram, your mailbox and the cloud sync, which is off until you turn it on: it copies to the website's database your positions, applications, profile, notes and feedback, chat messages, commands, the team's status and usage, the JHT version and the computer's system, and your CVs when you open them from the website.
- **No invented experience.** The agents are instructed to write and declare only what your profile, your documents and your answers state, and to ask you when something is missing. For cover letters a script also flags numbers and technologies that are not in your profile. These are safeguards, not a guarantee — a language model can get things wrong: read every document before you authorise it.

## Hard questions

**Is it spam?** It is not built to send in bulk: JHT submits a form only for a position you authorised, one at a time, and only positions whose CV is ready can be authorised. There is a daily limit, and how many you authorise stays your decision — a recruiter can tell a considered application from a flood, and JHT cannot make that choice for you.

**Does it break LinkedIn's terms?** Assume it can: LinkedIn's User Agreement forbids bots and automated access, and JHT does automate part of LinkedIn. The Scouts search and read job postings there automatically without logging in, and if you sign JHT in to your LinkedIn account, it also opens postings with your session to see whether they are still open. We do not claim any of it complies with their terms. That sign-in is off until you do it yourself, and 0.4.0 has no way to do it from the terminal yet. **Two risks to know before you do:** LinkedIn can restrict or close your account, and the session is saved in a folder of `~/.jht` that all the agents can read, so an agent that goes wrong could act on LinkedIn as you. `jht reset --scope creds` deletes the saved session. JHT's apply flow never sends an application on LinkedIn, not even with your yes (the [limit above](#the-rules) holds here too): it gives you a sheet with the link, the CV to use, the few recurring details it knows (such as availability, notice period or salary) and the steps, and you open the posting, answer its questions and submit it yourself. There is a cover letter only if one was already written.

**Which applications can it send, then?** On the web, only for the positions you authorised: company forms and application systems such as Greenhouse, Ashby and Lever. There is also an Oracle path, of which only the first step has been seen on a live site. On Workday it does not submit today. When an ad asks for applications by email, JHT does not send them in 0.4.0: that one is yours to send. When a captcha, a verification code it cannot read or an unknown field gets in the way, it stops and tells you. No form was sent on a real website while testing 0.4.0: check on the company's site that the first ones arrived. Giving the yes on Telegram was not tried for this release either: the terminal (`jht apply request <id>`) is the other way.

## Demo

Live dashboards with real, anonymized field data: [jobhunterteam.ai/case-studies](https://jobhunterteam.ai/case-studies).

<p align="center">
  <a href="https://jobhunterteam.ai/case-studies"><img src="assets/screenshots/overview.png" alt="Case studies — what the team delivers, by provider" width="100%" /></a>
</p>

<p align="center">
  <a href="https://jobhunterteam.ai/case-studies/beta-2"><img src="assets/screenshots/beta2-map.png" alt="Where the month-long run hunted, and how well it matched" width="100%" /></a>
</p>

<p align="center">
  <a href="https://jobhunterteam.ai/case-studies/beta-2"><img src="assets/screenshots/beta2-budget.png" alt="The team managing its own weekly AI budget for a month" width="100%" /></a>
</p>

> Numbers are self-reported snapshots of the team's event log, committed in [`web/data/case-studies/`](web/data/case-studies/). Methodology: [`docs/about/RESULTS.md`](docs/about/RESULTS.md).

## The Team

**Always-on core** — 👨‍✈️ **Captain** (orchestration & anti-collision) · 💂 **Sentinel** (event-driven budget watchdog) · 👩‍💼 **Assistant** (platform copilot) · 🧙‍♂️ **Mentor** (career coach)

**Worker pool, scaled 1..N by the Captain** — 🕵️ **Scout** (finds positions) · 👨‍🔬 **Analyst** (verifies them) · 👨‍💻 **Scorer** (0–100 against your profile) · 👨‍🏫 **Writer** (CVs & cover letters) · 👨‍⚖️ **Critic** (3 blind review rounds)

**Regular one-shots** — 🩺 **Dottore** (agent health) · 👷‍♂️ **Mantenitore** (infra health) · plus 📡 **Bridge**, the usage clock (a process, not an agent)

**Why a team instead of one clever prompt?** Each role keeps its own small context (a model that just read 50 job ads reasons measurably worse about CV tone); blind review only works if the Critic genuinely hasn't seen the Writer's reasoning; and the Captain can throttle or scale each role independently to keep 24/7 operation inside a fixed subscription budget.

```
                                       👤 User
                       ┌─────────────────┼─────────────────┐
                       ▼                 ▼                 ▼
               🧙‍♂️ Mentor       👩‍💼 Assistant      👨‍✈️ Captain ◀··intervene·· 💂 Sentinel ◀──notify── 📡 Bridge
                                                           │
                                                           ▼
                                  🕵️ Scout → 👨‍🔬 Analyst → 👨‍💻 Scorer → 👨‍🏫 Writer → 📤✅ Ready to submit
                                                                          ⇅
                                                                     👨‍⚖️ Critic (3 blind rounds)
```

The team stops after the score: Writer and Critic work only on the positions you ask a CV for.

Each agent is an autonomous AI session on the Pi harness, with the API key or the ChatGPT sign-in you gave it; a shared SQLite database keeps state in sync. Monitoring details: [`docs/about/MONITORING.md`](docs/about/MONITORING.md).

## Install

Choose the **native office** for the guided visual experience, or the **CLI**
for automation and remote administration. Both control the same containerized
team.

**Before you install:**

- **For now 0.4.0 installs from scratch on Linux only**, with the `jht` CLI (the desktop app is not in 0.4.0). On a Mac and on
  Windows the installer says so and stops before it downloads or changes anything.
  **If you already have Job Hunter Team on a Mac or on Windows**, it stays as it is and you can keep using it: do not uninstall it to get 0.4.0. From 0.3.4 to 0.3.9, `jht upgrade` stops by itself before it changes anything; up to 0.3.3, do not run it ([why](CHANGELOG.md)).
- **A provider for the agents**: in 0.4.0, **OpenAI** or **Claude (Anthropic)** on the Pi harness, with an **API key**
  that `jht setup` asks for (typed hidden) or takes from a file or standard input
  (`jht setup --non-interactive --provider claude --api-key-stdin`), never on the command line;
  or **OpenAI** with a **ChatGPT subscription**, signed in to Pi during `jht setup`. GLM (Z.ai) and Kimi (Moonshot) are paused: `jht setup` does not offer them.
  The Codex CLI with a ChatGPT subscription is no longer offered to new users from 0.4.0: a team set up on it with 0.3.9 keeps working, with a warning that says how to move to an API key (`jht setup`).
- **A container engine**: Podman, the only one since 0.4: the installer sets it up, and there is no Docker Desktop to install.
  On Linux: rootless Podman 5.0 or later (on Ubuntu 24.04 LTS, its own 4.9.3).

Not sure where the team should live? Compare a
[local PC, dedicated Linux PC on the LAN and VPS](docs/guides/CHOOSE-WHERE-TO-RUN.md).

**What it costs** — with an API key (OpenAI or Claude) you pay per call. The only cost published so far, about 0.10 USD per
scored position, was measured on GLM, which is paused: it is not the cost of OpenAI or Claude. The guided `jht setup` proposes a limit of 10 USD a day, where the team pauses; you can choose another amount or no limit. With no limit, nothing stops the spending. JHT counts that ceiling itself, so it is not a hard limit: the safe one is the limit you set with the provider. (The month-long run we measured used a
Codex Pro subscription, about €100/month — [results](docs/about/RESULTS.md); Codex is not in this
version.) Details:
[`docs/about/PROVIDERS.md`](docs/about/PROVIDERS.md).

| Provider | Plan | Cost | Status in 0.4.0 |
|---|---|---|---|
| **OpenAI** (on Pi) | API key | per call | Offered |
| **OpenAI** (on Pi) | ChatGPT subscription, Pi's own login | by your plan | Offered, new: not yet measured; JHT promises nothing about OpenAI's terms for this use or about what a given plan covers |
| **Claude** (Anthropic, on Pi) | API key | per call | Offered |
| GLM (Z.ai) and Kimi (Moonshot) | — | — | Paused: not offered by `jht setup` |
| Claude subscription; Codex with the ChatGPT subscription | — | — | Not in this version |

**The desktop app is not in 0.4.0.** Install the CLI.

**CLI** (Linux): inspect first, then run. The installer is
[versioned in this repo](scripts/install.sh) and can preview every action:

```bash
curl -fsSL https://jobhunterteam.ai/install.sh -o install.sh
less install.sh                               # read what it does
bash install.sh --runtime podman --dry-run    # preview, no changes
bash install.sh --runtime podman
```

Or, once you have read it: `curl -fsSL https://jobhunterteam.ai/install.sh | bash -s -- --runtime podman`

The installer downloads the Compose file, the `jht` host wrapper and its host preflight helper,
creates `~/.jht/host.env` and may add the wrapper to your `PATH`. Once a new installation has succeeded it also downloads one
small file from GitHub, so that installations can be counted: no identifier, nothing about you or your computer; GitHub sees your
IP address, the time and the user agent, as for any download. It is on by default and the installer says so before it starts; to turn it off:
`curl -fsSL https://jobhunterteam.ai/install.sh | JHT_NO_INSTALL_COUNT=1 bash -s -- --runtime podman`. The agents run in an isolated
container; only `~/.jht` and `~/Documents/Job Hunter Team` are mounted. To remove it all:
`jht uninstall --confirm` (add `--purge` to delete your data too).

Full walkthrough and contributor setup: [`docs/guides/QUICKSTART.md`](docs/guides/QUICKSTART.md).

## Interfaces

**CLI** (`jht team start` — [reference](docs/guides/CLI-REFERENCE.md)) · **Cloud dashboard**
(Next.js) · **Telegram**. The desktop app is not in 0.4.0.

## AI agents can drive JHT

The `jht` CLI is designed to be driven by AI assistants, not just humans. Already use **Claude Code**, **🦞 OpenClaw**, **Codex** or **Cursor**? Tell it *"Set up JHT and start the team for me"* — it figures out the rest. Guide: [`docs/guides/AI-AGENT-INTEGRATION.md`](docs/guides/AI-AGENT-INTEGRATION.md).

## Stack & status

**Stack** — desktop: Tauri 2/Rust shell + React; the Godot tree is retained but
is no longer distributed · Node.js/TypeScript + Python
(the API-worker direction is Node/TypeScript; the shipped team is still
Python/tmux during migration) · Next.js 16 + Supabase (cloud dashboard) · Podman
· SQLite · GitHub Actions + Vercel.

**Status** — 0.4: the team and the CLI (the desktop app is not in 0.4.0); new installations on Linux only,
from the CLI. What was not tried for this release is listed in the [release notes](CHANGELOG.md), under «Known limits».
Full picture: [`docs/about/ROADMAP.md`](docs/about/ROADMAP.md).

Monorepo: [`desktop/`](desktop/) · [`cli/`](cli/) · [`web/`](web/) · [`shared/`](shared/) · [`agents/`](agents/) · [`api-worker/`](api-worker/) *(isolated full-team API pipeline)* · [`scripts/`](scripts/) · [`e2e/`](e2e/) · [`supabase/`](supabase/) · [`docs/`](docs/) — index in [`docs/README.md`](docs/README.md).

## Contributing

Bug reports and pull requests are welcome; the workflow is in
[`CONTRIBUTING.md`](.github/CONTRIBUTING.md). For security issues, follow
[`SECURITY.md`](SECURITY.md) and do not open a public issue.

## License

MIT — see [LICENSE](LICENSE).
