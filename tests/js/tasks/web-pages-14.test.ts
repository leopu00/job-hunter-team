/** Test E2E batch 14 — SecretRef config, jht setup/doctor/reset CLI, FloatingChat (Badge rimosso: componente orfano cancellato) */
import { describe, it, expect } from "vitest";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const WEB = path.resolve(__dirname, "../../../web");
const CLI = path.resolve(__dirname, "../../../cli");
function readSrc(rel: string) {
  const direct = path.join(WEB, rel);
  const fullPath = fs.existsSync(direct) ? direct : path.join(WEB, "(protected)", rel);
  const raw = fs.readFileSync(fullPath, "utf-8").replace(/\r\n/g, "\n");
  const singleQuoted = raw.replace(/"/g, "'");
  const squashed = singleQuoted.replace(/\s+/g, " ").trim();
  return [raw, singleQuoted, squashed].join("\n/* normalized */\n");
}
function readCli(rel: string) { return fs.readFileSync(path.join(CLI, rel), "utf-8"); }
/** Sorgente non normalizzato: serve a chi fa parsing, non `toContain`. */
function readWebRaw(rel: string) {
  return fs.readFileSync(path.join(WEB, rel), "utf-8").replace(/\r\n/g, "\n");
}

/* ── SecretRef (shared/config) — test funzionali ── */
describe("SecretRef", () => {
  it("resolveSecret: plaintext + string legacy + env ref + undefined", async () => {
    const { resolveSecret } = await import("../../../shared/config/secret-ref");
    expect(resolveSecret({ type: "plaintext", value: "sk-test" })).toBe("sk-test");
    expect(resolveSecret("legacy-key")).toBe("legacy-key");
    expect(resolveSecret(undefined)).toBe("");
    process.env.__JHT_TEST_KEY = "from-env";
    expect(resolveSecret({ type: "ref", source: "env", id: "__JHT_TEST_KEY" })).toBe("from-env");
    delete process.env.__JHT_TEST_KEY;
  });
  it("createSecretRef: 4 modi — plaintext/env/file/exec", async () => {
    const { createSecretRef } = await import("../../../shared/config/secret-ref");
    expect(createSecretRef("plaintext", "sk")).toEqual({ type: "plaintext", value: "sk" });
    expect(createSecretRef("env", "KEY")).toEqual({ type: "ref", source: "env", id: "KEY" });
    expect(createSecretRef("file", "/tmp/k")).toEqual({ type: "ref", source: "file", path: "/tmp/k" });
    expect(createSecretRef("exec", "op read")).toEqual({ type: "ref", source: "exec", command: "op read" });
  });
  it("describeSecret: non espone valori completi, mostra ref", async () => {
    const { describeSecret } = await import("../../../shared/config/secret-ref");
    expect(describeSecret(undefined)).toBe("non configurato");
    expect(describeSecret("sk-12345678rest")).toContain("****");
    expect(describeSecret({ type: "ref", source: "env", id: "MY_KEY" })).toBe("env:MY_KEY");
    expect(describeSecret({ type: "ref", source: "file", path: "/tmp/k" })).toBe("file:/tmp/k");
    expect(describeSecret({ type: "ref", source: "exec", command: "op read secret" })).toContain("exec:");
  });
});

/* ── jht setup CLI ── */
describe("jht setup CLI", () => {
  const src = readCli("src/commands/setup.js");
  it("registerSetupCommand + options: provider, auth-method, api-key, secret-mode, model", () => {
    expect(src).toContain("export function registerSetupCommand");
    expect(src).toContain("'setup'");
    // --workspace rimosso: path JHT ora fissi (~/.jht + ~/Documents/Job Hunter Team)
    for (const o of ["--non-interactive", "--provider", "--auth-method", "--api-key", "--secret-mode", "--model", "--skip-health", "--reset"])
      expect(src).toContain(o);
    expect(src).not.toContain("--workspace");
  });
  it("runSetupWizard + runNonInteractiveSetup + WizardCancelledError, and no banner box of its own", () => {
    expect(src).not.toContain("printBanner"); expect(src).toContain("runSetupWizard");
    expect(src).toContain("runNonInteractiveSetup"); expect(src).toContain("WizardCancelledError");
  });
});

/* ── jht doctor CLI ── */
describe("jht doctor CLI", () => {
  const src = readCli("src/commands/doctor.js");
  it("registerDoctorCommand + the check functions", () => {
    expect(src).toContain("export function registerDoctorCommand");
    expect(src).toContain("'doctor'");
    for (const fn of ["nodeIsTooOld", "checkConfig", "checkProvider", "checkApiKey", "checkDatabase", "checkDeps", "checkWorkers"])
      expect(src).toContain(`function ${fn}`);
  });
  it("5 sezioni diagnostica: Environment, Config, AI provider, Database, Team; riassunto prima, --all e --json", () => {
    // the names of the sections are texts of the catalog (the screens follow the language of the person)
    const english = readCli("src/lib/texts/en.js");
    for (const sec of ["Environment", "Config", "AI provider", "Database", "Team"])
      expect(english).toContain(`'doctor.sec_${sec === "AI provider" ? "provider" : sec.toLowerCase()}': '${sec}'`);
    expect(src).toContain("--all"); expect(src).toContain("--json");
  });
  it("deps required node/npm/tmux/git + optional claude/pandoc/typst/python3", () => {
    for (const d of ["node", "npm", "tmux", "git"]) expect(src).toContain(`'${d}'`);
    for (const d of ["claude", "pandoc", "typst", "python3"]) expect(src).toContain(`'${d}'`);
  });
});

/* ── jht reset CLI ── */
describe("jht reset CLI", () => {
  const src = readCli("src/commands/reset.js");
  it("registerResetCommand + SCOPES 3: config/creds/full + options", () => {
    expect(src).toContain("export function registerResetCommand");
    expect(src).toContain("'reset'"); expect(src).toContain("SCOPES");
    for (const s of ["config", "creds", "full"]) expect(src).toContain(`${s}:`);
    expect(src).toContain("--scope"); expect(src).toContain("--non-interactive"); expect(src).toContain("--confirm-reset");
  });
  it("buildDeleteList + executeReset + pathExists + countFiles + confirm", () => {
    expect(src).toContain("function buildDeleteList"); expect(src).toContain("function executeReset");
    expect(src).toContain("function pathExists"); expect(src).toContain("function countFiles");
    expect(src).toContain("say('reset.confirm'");
  });
  it("il protocollo host include i volumi broker nella conferma e segnala il nuovo login", () => {
    expect(src).toContain("JHT_HOST_RESET_PROTOCOL");
    expect(src).toContain("HOST_RESET_CONFIRMED_EXIT = 20");
    for (const volume of ["jht-secrets", "jht-broker-state", "jht-broker-sock", "jht-telegram-secrets", "jht-telegram-state", "jht-telegram-inbox", "jht-media-in", "jht-media-out"])
      expect(src).toContain(volume);
    expect(src).toContain("say('reset.warn.broker'");
  });
  it("segnala al wrapper solo un reset confermato e completato", () => {
    const home = fs.mkdtempSync(path.join(os.tmpdir(), "jht-reset-host-protocol-"));
    const config = path.join(home, "jht.config.json");
    fs.writeFileSync(config, "{}\n");
    try {
      const run = spawnSync(
        process.execPath,
        ["--input-type=module", "-e",
          "import { Command } from 'commander'; import { registerResetCommand } from './src/commands/reset.js'; " +
          "const p = new Command(); registerResetCommand(p); " +
          "await p.parseAsync(['node','jht','reset','--scope','config','--non-interactive','--confirm-reset']);"],
        { cwd: CLI, encoding: "utf-8", env: { ...process.env, JHT_HOME: home, JHT_LANG: "en", JHT_HOST_RESET_PROTOCOL: "1" } },
      );
      expect(run.status).toBe(20);
      expect(fs.existsSync(config)).toBe(false);
      expect(run.stdout + run.stderr).toContain("jht-broker-state");
      expect(run.stdout + run.stderr).toContain("jht-telegram-secrets");
      expect(run.stdout + run.stderr).toContain("The saved mail password, the Telegram tokens and the logins of the portals will be deleted too");
      // the volumes go after this process ends: it does not call the reset finished
      expect(run.stdout + run.stderr).not.toContain("Reset finished");

      fs.writeFileSync(config, "{}\n");
      const refused = spawnSync(
        process.execPath,
        ["--input-type=module", "-e",
          "import { Command } from 'commander'; import { registerResetCommand } from './src/commands/reset.js'; " +
          "const p = new Command(); registerResetCommand(p); " +
          "await p.parseAsync(['node','jht','reset','--scope','config','--non-interactive']);"],
        { cwd: CLI, encoding: "utf-8", env: { ...process.env, JHT_HOME: home, JHT_LANG: "en", JHT_HOST_RESET_PROTOCOL: "1" } },
      );
      expect(refused.status).toBe(1);
      expect(fs.existsSync(config)).toBe(true);
    } finally {
      fs.rmSync(home, { recursive: true, force: true });
    }
  });
});

/* ── FloatingChat ── */
describe("FloatingChat", () => {
  const src = readSrc("app/components/FloatingChat.tsx");
  // Le stringhe tradotte non stanno più nel componente ma nel dizionario
  // accanto: qui si verifica che il componente CHIEDA quelle voci, non che
  // le contenga: il testo italiano è materia del dizionario.
  it("export default FloatingChat + Message/Suggestion types + chat-slide-up", () => {
    expect(src).toMatch(/export default function FloatingChat/);
    expect(src).toContain("type Message"); expect(src).toContain("type Suggestion");
    expect(src).toContain("chat-slide-up");
  });
  it("fetchHistory + send + suggestions + stato 'sta pensando' + Enter + aria-label", () => {
    expect(src).toContain("fetchHistory"); expect(src).toContain("const send");
    expect(src).toContain("suggestions");
    expect(src).toContain('tr("thinking")');
    expect(src).toContain("'Enter'");
    expect(src).toContain('tr("open_assistant")');
  });
  it("il dizionario traduce OGNI voce che il componente chiede, in ogni lingua", () => {
    // Prima qui si cercavano due stringhe italiane ("Sto pensando", "Apri AI
    // Assistant") dentro il dizionario: potevano stare sotto qualunque
    // chiave, e il legame col componente non era verificato. Il contratto
    // vero è fra tre file — le lingue di i18n/config.ts, le chiavi che
    // FloatingChat.tsx chiede con tr(), le voci che il dizionario offre — ed
    // è quello che si controlla qui.
    const component = readWebRaw("app/components/FloatingChat.tsx");
    const dictRaw = readWebRaw("app/components/FloatingChat.i18n.ts");
    const cfg = readWebRaw("i18n/config.ts").replace(/"/g, "'");

    const locales = Array.from(
      cfg.match(/export const locales:[^=]*=\s*\[([^\]]*)\]/)![1].matchAll(/'([^']+)'/g),
    ).map((m) => m[1]);
    expect(locales.length).toBeGreaterThanOrEqual(7);

    const asked = [
      ...new Set(Array.from(component.matchAll(/\btr\(\s*"([^"]+)"\s*\)/g)).map((m) => m[1])),
    ];
    expect(asked.length).toBeGreaterThan(0);

    const entries = new Map(
      Array.from(dictRaw.matchAll(/^ {2}(\w+):\s*\{([^}]*)\}/gm)).map((m) => [
        m[1],
        Array.from(m[2].matchAll(/(\w+):/g)).map((k) => k[1]),
      ]),
    );

    for (const key of asked) {
      expect(entries.has(key)).toBe(true);
      for (const loc of locales) expect(entries.get(key)).toContain(loc);
    }
  });
  it("il layout non importa più il componente", () => {
    // La feature è ferma, non rimossa: chi la rimonta deve accendere anche
    // il flag lato server, altrimenti la chat torna visibile e ogni
    // messaggio prende un 404. Le due cose vanno riattivate insieme.
    expect(readSrc("app/layout.tsx")).not.toMatch(/dynamic\([^)]*FloatingChat/);
  });
});

/* ── /api/ai-assistant — gate di spesa ── */
describe("api/ai-assistant flag", () => {
  // Il gate vive in una route mai importata dai test: typecheck e build non
  // possono accorgersi se sparisce, quindi lo si asserisce sul sorgente.
  const src = readSrc("app/api/ai-assistant/route.ts");
  it("la POST è dietro JHT_AI_ASSISTANT_ENABLED, spento di default", () => {
    expect(src).toContain("JHT_AI_ASSISTANT_ENABLED");
    // Spento di default = si accende SOLO con un valore esplicito.
    expect(src).toMatch(/isAssistantEnabled[^}]*===\s*['"]1['"]/);
  });
  it("il gate precede chiave, rate limit e fetch upstream, e risponde 404", () => {
    const body = src.slice(src.indexOf("export async function POST"));
    const gate = body.indexOf("if (!isAssistantEnabled())");
    expect(gate).toBeGreaterThanOrEqual(0);
    expect(gate).toBeLessThan(body.indexOf("requireAuth()"));
    expect(gate).toBeLessThan(body.indexOf("checkRateLimit"));
    expect(gate).toBeLessThan(body.indexOf("getAssistantConfig()"));
    expect(gate).toBeLessThan(body.indexOf("fetch(OPENAI_RESPONSES_URL"));
    expect(body.slice(gate, gate + 300)).toContain("status: 404");
  });
});

/* ── SecretRef JS wizard (cli) ── */
describe("SecretRef wizard (JS)", () => {
  const src = readCli("wizard/secret-ref.js");
  it("export resolveSecret + formatSecretForConfig + describeSecret", () => {
    expect(src).toContain("export function resolveSecret");
    expect(src).toContain("export function formatSecretForConfig");
    expect(src).toContain("export function describeSecret");
  });
  it("supporta env/file/exec/plaintext + non espone valori ('****')", () => {
    expect(src).toContain("'env'"); expect(src).toContain("'file'"); expect(src).toContain("'exec'");
    expect(src).toContain("'plaintext'"); expect(src).toContain("plaintext (hidden)");
  });
});
