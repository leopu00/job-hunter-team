/** T362 13/15: load the actual seven-language role prompts and pair them with
 * the production facts of a refused Scorer. A contract test, not an LLM
 * judgement: it does not claim that a model's free-form answer is guaranteed.
 */
import { chmodSync, mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { composeSystemPrompt, loadRolePrompt } from "../src/parity/role-prompt.ts";
import { pythonSkillsOfThisTree, runPython } from "./helpers/python-skills.ts";

const REPO = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "..");
const skills = pythonSkillsOfThisTree();
const LANGS = ["en", "it", "hu", "es", "de", "fr", "pt"] as const;
// Words the actual prompt must prohibit for a stopped role, in each language.
const promises: Record<string, string[]> = {
  en: ["starting", "on its way", "working on it"],
  it: ["parte", "sta arrivando", "ci sta lavorando"],
  hu: ["indul", "érkezik", "dolgozik rajta"],
  es: ["empieza", "está en camino", "está trabajando en ello"],
  de: ["startet", "unterwegs", "arbeitet"],
  fr: ["démarre", "arrive", "travaille"],
  pt: ["arranca", "está a chegar", "está a trabalhar nisso"],
};
let home: string;
beforeEach(() => {
  home = mkdtempSync(join(tmpdir(), "jht-role-refusals-"));
  mkdirSync(join(home, "profile"));
  writeFileSync(join(home, "profile", "ready.flag"), "ready");
});
afterEach(() => rmSync(home, { recursive: true, force: true }));

function facts(lang: string, settled = false) {
  if (settled) writeFileSync(join(home, "profile", "onboarding-done.flag"), "done");
  const out = runPython(skills!, ["-c", `
import json
import role_refusals as r
r.update('scorer', 'profile_open')
print(json.dumps(r.snapshot(sessions={}, sessions_known=True), ensure_ascii=False))
`], { JHT_HOME: home, JHT_DB: join(home, "missing.db"), JHT_LANG: lang });
  expect(out.status, out.stderr).toBe(0);
  return JSON.parse(out.stdout) as { roles: { status: string; reason: string; last_reason?: string; action: string; message: string; refused_at: number; checked_at: number }[] };
}

describe("refusal facts and rendered production prompts", () => {
  it.skipIf(skills === null).each(LANGS)("%s: both production role prompts prohibit optimistic handoffs", async (locale) => {
    const state = facts(locale);
    const row = state.roles[0]!;
    expect(row.status).toBe("blocked");
    expect(row.reason).toBe("profile_open");
    expect(row.refused_at).toBeLessThanOrEqual(row.checked_at);
    const catalog = JSON.parse(readFileSync(join(REPO, "shared/locales", `${locale}.json`), "utf8")) as Record<string, string>;
    expect(row.message).toBe(catalog["role_refusal.profile_open"]);
    for (const role of ["capitano", "assistente"]) {
      const loaded = await loadRolePrompt({ appRoot: REPO, role, locale });
      const rendered = composeSystemPrompt(loaded, "");
      const rule = rendered.split("## T362-13/15")[1]!.split("\n---")[0]!;
      expect(rule).not.toContain("[ROLE-REFUSALS]");
      expect(Math.ceil(rule.length * 1.1 / 3)).toBeLessThan(150);
      for (const promise of promises[locale]!) expect(rule).toContain(promise);
      expect(rule).toContain("Scorer");
      expect(rule).toContain("Analista");

    }
  });

  it.skipIf(skills === null).each(LANGS)("%s: opening the profile gate still requires a verified role start", (locale) => {
    const row = facts(locale, true).roles[0]!;
    expect(row.status).toBe("stopped");
    expect(row.reason).toBe("unknown");
    expect(row.last_reason).toBe("profile_open");
    expect(row.action).toBe("start_or_ask");
    const catalog = JSON.parse(readFileSync(join(REPO, "shared/locales", `${locale}.json`), "utf8")) as Record<string, string>;
    expect(row.message).toBe(catalog["role_refusal.stopped"]);
    expect(row.message).not.toContain("rc 75");
    expect(row.message).not.toContain("role-refusals");
  });
});

// R5: exercise the real native mailbox, not Python facts beside an unrelated prompt.
import { createSentinelTools } from "../src/parity/skills/sentinel.ts";
it.skipIf(skills === null).each(LANGS)("R5 %s: real native mailbox parity and no promise of unavailable TUI facts", async (locale) => {
  mkdirSync(join(home, "logs"), { recursive: true });
  writeFileSync(join(home, "logs/bridge-mailbox.jsonl"), JSON.stringify({ msg: "KEEP THIS VERDICT" }) + "\n");
  mkdirSync(join(home, "bin"));
  writeFileSync(join(home, "bin/tmux"), '#!/bin/sh\necho "no server running" >&2\nexit 1\n');
  chmodSync(join(home, "bin/tmux"), 0o700);
  const env = { JHT_HOME: home, JHT_LANG: locale, PATH: join(home, "bin") + delimiter + (process.env["PATH"] ?? "") };
  if (skills !== null) {
    const recorded = runPython(skills, ["role_refusals.py", "record", "scorer", "profile_open"], env);
    expect(recorded.status).toBe(0);
  }
  const mailbox = createSentinelTools({ jhtHome: home }).find((tool) => tool.spec.name === "bridge_mailbox")!;
  const actual = await mailbox.execute(mailbox.spec.schema.parse({ args: ["drain"] }), {} as never);
  expect(actual.ok).toBe(true);
  expect(actual.content).toContain("KEEP THIS VERDICT");
  writeFileSync(join(home, "logs/bridge-mailbox.cursor"), "0");
  if (skills !== null) {
    const python = runPython(skills, ["bridge_mailbox.py", "drain"], env);
    expect(python.status).toBe(0);
    expect(python.stdout).toContain("[ROLE-REFUSALS]");
    // The declared TUI-only extension is absent from the native transport.
    // Its ordinary verdicts must still have exactly the same bytes.
    const verdicts = python.stdout.split("\n").filter((line) => !line.startsWith("[ROLE-REFUSALS]")).join("\n");
    expect(actual.content.trimEnd()).toBe(verdicts.trimEnd());
  }
  for (const role of ["capitano", "assistente"]) {
    const loaded = await loadRolePrompt({ appRoot: REPO, role, locale });
    const rule = composeSystemPrompt(loaded, "").split("## T362-13/15")[1]!.split("\n---")[0]!;
    expect(actual.content.includes("[ROLE-REFUSALS]") || !rule.includes("[ROLE-REFUSALS]")).toBe(true);
  }
});
