# 💳 Providers & Pricing

**0.4.0 offers three ways to power the team, all on Pi: an API key from OpenAI, an API key from Claude (Anthropic), or OpenAI with a ChatGPT subscription.** `jht setup` (guided and `--non-interactive`) offers those three. GLM (Z.ai) and Kimi (Moonshot) are paused: the setup does not offer them in this release.

| Way | How you pay | Agents run on | Status in 0.4.0 |
|---|---|---|---|
| 🟢 **Pi with OpenAI** | an **API key**, billed per call by the provider | the Pi harness | ✅ offered |
| 🟢 **Pi with OpenAI** | a **ChatGPT subscription**, signed in with Pi's own login (not Codex's) | the Pi harness | ✅ offered, new: not yet measured; JHT promises nothing about OpenAI's terms for this use or about what a given plan covers |
| 🟢 **Pi with Claude (Anthropic)** | an **API key**, billed per call by the provider | the Pi harness | ✅ offered |
| ⏸️ GLM (Z.ai) and Kimi (Moonshot) | — | — | ⏸️ paused, not offered by `jht setup` |
| 🔵 Codex (OpenAI) with a ChatGPT subscription | subscription | Codex CLI | ⏳ not in 0.4.0 |

The services a release offers are one list in the code (`shared/runtime/release-providers.js`). A team set up with 0.3.9 on the ChatGPT subscription (Codex) keeps working in 0.4.0, with one warning that says the subscription is no longer offered to new users and how to move to an API key (`jht setup`, choose OpenAI or Claude and paste its key). A team configured on any other service that is not offered keeps its configuration: `jht doctor` says it is not supported in this release and what to do.

## 🔵 Codex: subscription (not in 0.4.0)

`jht setup` (or the app) signs you in with your ChatGPT account. The team runs inside the plan's 5-hour and weekly windows:

1. **🛡️ Sentinel** watches the usage in real time and slows the team down if it goes too fast.
2. **🌉 Bridge** samples the usage on a fixed clock and projects when the team would hit 100% of the window.

Together they aim each window at **92%** without crossing 100% (which would rate-limit and freeze the team). Measured: a 30-day autonomous run on Codex Pro found 658 positions and scored 520, closing every week at 99–100% with no overshoot ([Case Study #4](RESULTS.md#-case-study-4--the-finance-profile--codex-pro-one-month-autonomous-run)). Numbers in [`MONITORING.md`](MONITORING.md).

The plan matters: the app asks which one you have (a card in the Assistant's chat) and sizes the team to it.

## 🟢 Pi with OpenAI and a ChatGPT subscription

Choose OpenAI in `jht setup` and answer that Pi signs in with the ChatGPT subscription: no key is asked, `jht setup` gives the link of the sign-in and waits for your browser (the Codex CLI is not involved), and the team starts when the sign-in is there. To do it again: `jht login chatgpt`. Without the guided setup: `jht setup --non-interactive --provider openai --harness pi --auth-method subscription`, then `jht setup` (keep the configuration) to sign in to Pi. This way is new in 0.4.0 and not yet measured; JHT promises nothing about OpenAI's terms for this use or about what a given plan covers. A team on Codex with the subscription from 0.3.9 is a different thing: it keeps running on Codex, as above.

## 🟢 Pi with an API key (OpenAI, Claude)

```bash
jht setup                                                      # guided: the key is typed hidden
jht setup --non-interactive --provider openai --api-key-file <file>  # OpenAI: the key is OPENAI_API_KEY; or: … --api-key-stdin < <file>
jht setup --non-interactive --provider claude --api-key-file <file>  # Claude (Anthropic): the key is ANTHROPIC_API_KEY
```

The harness is Pi (`--harness pi` is the default and the only one accepted in 0.4.0). The guided setup asks which provider and checks the key with it before it keeps it. The key is read from a file or from stdin, kept off the command line (`--api-key` works but leaves the key in your shell history), and handed to the agents only through their environment. To give the provider a new key, run `jht setup` again with it: the team's other settings stay.

Models per role (`shared/runtime/provider-models.list`): on OpenAI the Captain, the Writer, the Critic and the Mentor use `gpt-5.6-sol`, the Scorer, the Assistant and the Closer `gpt-5.6-terra`, the Scout, the Analyst and the Sentinel `gpt-5.6-luna`; on Claude the same split with `claude-opus-5-5`, `claude-sonnet-5-5` and `claude-haiku-5-5`.

An API key has **no usage window**: nothing paces the team but a limit. The guided `jht setup` proposes 10 USD a day; you can choose another amount or no limit. To set or change it later (`none` removes it):

```bash
jht budget set --daily-usd 10
```

It is saved in `~/.jht/jht.config.json`. A ceiling on the tokens of an hour is optional and is written there by hand:

```json
"no_quota_cap": {"usd": 10, "tokens_per_hour": 500000}
```

`usd` is compared with what the agents spent today, in dollars (as measured by Pi), `tokens_per_hour` with what they processed in the last hour. The older key `eur` is still read, and converted to dollars. At the ceiling the team pauses (nothing is lost) and resumes the next day, when the hour drops below the limit, or when you raise the ceiling. Without a ceiling the team keeps spending and tells you once a day how much. Set a limit with the provider too.

Measured cost, on GLM only, which is paused in this release (no figure for OpenAI or Claude is published yet; 30 minutes, fake persona on real job ads): **2.38 USD for 24 scored positions**, about 0.10 USD per score. The Assistant's onboarding with a CV cost 0.4–0.7 USD in the test runs, on GLM too. For OpenAI and Claude, `jht setup` gives an estimate of 1 to 2 USD, not a measurement.

## ⚖️ Terms of service

JHT drives each provider through its official tool (Pi with your key): no scraping, no reverse-engineered endpoints. Providers' terms change and automation policies differ between plans: **read your provider's current terms** before running a team around the clock, and prefer an account or key used only by JHT, also to keep the budget readable.

## 📜 History

[ADR-0004](../adr/0004-subscription-only-no-api-keys.md) (subscriptions only) is superseded by [ADR-0012](../adr/0012-desktop-setup-matrix.md). Measured before 0.4 and kept as history: Claude Max x20 held each window within ±5% of target; Claude Pro (~€20) ran out before an agent finished a useful session. The headless [API team](../guides/API-TEAM.md) is a separate path, in rehearsal on a test VPS.
