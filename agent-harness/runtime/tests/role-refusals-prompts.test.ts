/** T362 13/15: load the actual seven-language role prompts and pair them with
 * the production facts of a refused Scorer. A contract test, not an LLM
 * judgement: it does not claim that a model's free-form answer is guaranteed.
 */
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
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
  it.skipIf(skills === null).each(LANGS)("%s: both roles receive a refusal reason and prohibit optimistic handoffs", async (locale) => {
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
      expect(rule).toContain("role_refusals");
      expect(rule).toContain("[ROLE-REFUSALS]");
      for (const field of ["status", "refused_at", "checked_at", "message", "action"]) expect(rule).toContain(field);
      for (const promise of promises[locale]!) expect(rule).toContain(promise);
      expect(rule).toContain("Scorer");
      expect(rule).toContain("Analista");
      if (role === "capitano") expect(rule).toContain("burst-reserve");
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
