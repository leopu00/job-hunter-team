# ⌨️ cli — the `jht` command-line interface

The `jht` CLI is the primary control surface for Job Hunter Team. The same surface
is used by humans, by the native Godot app, and by AI agents driving JHT
(see [`docs/guides/AI-AGENT-INTEGRATION.md`](../docs/guides/AI-AGENT-INTEGRATION.md)).

- **Package:** `jht-cli` · **Bin:** `jht` → [`bin/jht.js`](bin/jht.js)
- **Stack:** Node.js · Commander

## Terminal symbols

On Windows, an unrecognized console uses plain symbols and omits emoji. Windows
Terminal keeps Unicode symbols. Font support cannot be detected directly: set
`$env:JHT_UNICODE = '0'` for ASCII or `$env:JHT_UNICODE = '1'` for Unicode before
running `jht setup` or another CLI command. The setting affects UI decoration,
including help transported without a TTY. Values, paths, artifact contents and
machine output keep their original contents. Accented letters are preserved.

## Layout

```
bin/            entry point (jht.js)
src/
  program.js    Commander program wiring
  commands/     one file per command (~40): setup, team, providers,
                cloud, doctor, sentinella, positions, profile, cron, …
  auth/         OAuth / provider login flows
  lib/          shared helpers (e.g. file-bridge-poller.js)
  utils/        misc utilities
  jht-paths.js  canonical paths resolver
wizard/         interactive setup wizard
```

## Run

```bash
npm start            # from cli/  →  runs bin/jht.js
jht team start       # once installed on PATH
jht --help           # short "essential" help (5 commands)
jht help             # list all commands
```

`jht`, `jht --help` and `jht -h` deliberately print a shortened help so a fresh
install isn't buried under 40+ subcommands; `program.js` swaps
`helpInformation` for the `ESSENTIAL_HELP` constant. The full list stays one
keystroke away as `jht help`.

## Read an existing VPS team

`jht existing-team` uses a one-shot native companion and the same account,
SSH pin, runtime validation and read-only queries as the desktop core. It
currently requires an existing local desktop profile and its approved runtime
candidate; it does not provision a VPS or create a team.

Build the `jht-existing-team` native binary with the desktop build process.
Install it beside `cli/bin/jht.js`, or set an explicit absolute development path:

```bash
export JHT_EXISTING_TEAM_COMPANION=/absolute/path/to/jht-existing-team
jht existing-team connect --profile <local-profile-id> --team <expected-team-id>
jht existing-team list --profile <local-profile-id> --limit 5
jht existing-team detail <position-id> --profile <local-profile-id>
jht existing-team list --profile <local-profile-id> --query <text>
jht existing-team facets --profile <local-profile-id>
jht existing-team stats --profile <local-profile-id>
jht existing-team profile --profile <local-profile-id> [--digest]
```

Commands return JSON and a nonzero exit code on failure. A verified connection
can report `readiness: false` when ASSISTENTE is not running; reading positions
does not start agents or invoke a provider. Reconnecting revalidates the same
selected runtime and does not replace another selection. This preview requires
a companion built for the client platform; distribution packaging is separate.

Without `--digest`, `jht existing-team profile` prints the candidate's own
profile (the whitelisted fields of `candidate_profile.yml` and the summaries,
with their text) to stdout: treat that output as personal data. With `--digest`
it prints only the envelope, and for the profile file and each summary its
state, bytes and sha256, `parse`, `kept`, `dropped`, `included` and `of`, and
the name and kind of each field present, with the length of a string, array or
object (not of a boolean, a number or a null, which would give the value): no
value, and a summary name
other than the four conventional ones (`about`, `goals`, `preferences`,
`strengths`) is replaced by a hash of itself.

## See also

- Full command reference: [`docs/guides/CLI-REFERENCE.md`](../docs/guides/CLI-REFERENCE.md)
- AI-agent integration: [`docs/guides/AI-AGENT-INTEGRATION.md`](../docs/guides/AI-AGENT-INTEGRATION.md)
- Shared logic lives in [`shared/`](../shared/).
