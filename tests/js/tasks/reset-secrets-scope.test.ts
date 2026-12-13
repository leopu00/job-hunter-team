/**
 * `jht reset` e la sessione LinkedIn salvata sul disco.
 *
 * Il profilo del browser per LinkedIn sta in `$JHT_HOME/secrets/linkedin-profile` (controllo delle
 * posizioni) e in `$JHT_HOME/.cache/linkedin/` (candidature) e contiene la sessione della persona. Il reset `creds` ("config + credentials + sessions") non lo toccava:
 * chi azzerava le credenziali si ritrovava la sessione sul disco. Ora `secrets/` e' nello
 * scope `creds` (e `full` cancella tutto `~/.jht`); lo scope `config` resta solo il config.
 *
 * Sintetico: una cartella temporanea come JHT_HOME, un file finto nel profilo.
 */
import { describe, it, expect } from "vitest";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const CLI = path.resolve(__dirname, "../../../cli");

function homeWithProfile() {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), "jht-reset-secrets-"));
  fs.writeFileSync(path.join(home, "jht.config.json"), "{}\n");
  fs.mkdirSync(path.join(home, "credentials"));
  fs.mkdirSync(path.join(home, "secrets", "linkedin-profile"), { recursive: true });
  fs.writeFileSync(path.join(home, "secrets", "linkedin-profile", "Cookies"), "synthetic");
  fs.mkdirSync(path.join(home, ".cache", "linkedin", "profile"), { recursive: true });
  fs.writeFileSync(path.join(home, ".cache", "linkedin", "profile", "Cookies"), "synthetic");
  fs.mkdirSync(path.join(home, ".cache", "playwright"), { recursive: true });
  fs.mkdirSync(path.join(home, "workspace"));
  fs.writeFileSync(path.join(home, "workspace", "keep.txt"), "mine");
  return home;
}

function reset(home: string, scope: string, deps?: string, extra: Record<string, string> = {}) {
  return spawnSync(
    process.execPath,
    ["--input-type=module", "-e",
      "import { Command } from 'commander'; import { registerResetCommand } from './src/commands/reset.js'; " +
      "const p = new Command(); registerResetCommand(p); " +
      `await p.parseAsync(['node','jht','reset','--scope','${scope}','--non-interactive','--confirm-reset']);`],
    { cwd: CLI, encoding: "utf-8", env: { ...process.env, JHT_LANG: "en", JHT_HOME: home, ...(deps ? { JHT_DEPS_PREFIX: deps } : {}), ...extra } },
  );
}

describe("jht reset e secrets/linkedin-profile", () => {
  it("lo scope creds cancella la sessione LinkedIn e lascia il workspace", () => {
    const home = homeWithProfile();
    try {
      const run = reset(home, "creds");
      expect(run.status).toBe(0);
      expect(fs.existsSync(path.join(home, "secrets"))).toBe(false);
      expect(fs.existsSync(path.join(home, ".cache", "linkedin"))).toBe(false);
      expect(fs.existsSync(path.join(home, ".cache", "playwright"))).toBe(true); // il resto della cache non e' sessione LinkedIn
      expect(fs.existsSync(path.join(home, "credentials"))).toBe(false);
      expect(fs.existsSync(path.join(home, "jht.config.json"))).toBe(false);
      expect(fs.readFileSync(path.join(home, "workspace", "keep.txt"), "utf-8")).toBe("mine");
      expect(run.stdout + run.stderr).toContain("~/.jht/secrets/");
    } finally {
      fs.rmSync(home, { recursive: true, force: true });
    }
  });

  it("lo scope config tocca solo il config", () => {
    const home = homeWithProfile();
    try {
      const run = reset(home, "config");
      expect(run.status).toBe(0);
      expect(fs.existsSync(path.join(home, "jht.config.json"))).toBe(false);
      expect(fs.existsSync(path.join(home, "secrets", "linkedin-profile", "Cookies"))).toBe(true);
      expect(fs.existsSync(path.join(home, ".cache", "linkedin", "profile", "Cookies"))).toBe(true);
    } finally {
      fs.rmSync(home, { recursive: true, force: true });
    }
  });

  it("lo scope full cancella tutto, secrets compreso", () => {
    const home = homeWithProfile();
    try {
      const run = reset(home, "full");
      expect(run.status).toBe(0);
      expect(fs.existsSync(path.join(home, "secrets"))).toBe(false);
      expect(fs.existsSync(path.join(home, ".cache"))).toBe(false);
    } finally {
      fs.rmSync(home, { recursive: true, force: true });
    }
  });

  // The keys of glm and kimi that `jht setup` keeps live on the container's volume (JHT_DEPS_PREFIX/keys), not in ~/.jht.
  function homeWithStoredKey() {
    const home = homeWithProfile();
    const deps = fs.mkdtempSync(path.join(os.tmpdir(), "jht-reset-deps-"));
    fs.mkdirSync(path.join(deps, "keys"), { mode: 0o700 });
    fs.writeFileSync(path.join(deps, "keys", "glm.key"), "synthetic-key-not-real\n", { mode: 0o600 });
    fs.mkdirSync(path.join(deps, "npm-global"));
    return { home, deps };
  }

  it("lo scope creds e lo scope full cancellano anche le chiavi tenute dal setup, e solo quelle (non il resto del volume)", () => {
    for (const scope of ["creds", "full"]) {
      const { home, deps } = homeWithStoredKey();
      try {
        const run = reset(home, scope, deps);
        expect(run.status).toBe(0);
        expect(fs.existsSync(path.join(deps, "keys"))).toBe(false);
        expect(fs.existsSync(path.join(deps, "npm-global"))).toBe(true);
        expect(run.stdout + run.stderr).toContain("API keys kept by the setup");
      } finally {
        fs.rmSync(home, { recursive: true, force: true });
        fs.rmSync(deps, { recursive: true, force: true });
      }
    }
  });

  it("lo scope config lascia le chiavi dov'erano", () => {
    const { home, deps } = homeWithStoredKey();
    try {
      expect(reset(home, "config", deps).status).toBe(0);
      expect(fs.readFileSync(path.join(deps, "keys", "glm.key"), "utf-8")).toBe("synthetic-key-not-real\n");
    } finally {
      fs.rmSync(home, { recursive: true, force: true });
      fs.rmSync(deps, { recursive: true, force: true });
    }
  });
});

const asUser = process.platform === "win32" || process.getuid?.() === 0 ? it.skip : it; // root writes where the bits say no

describe("what is said is what happened", () => {
  // in the container the folder is the mount /jht_home, under a root the team cannot write: it can be emptied, never removed
  asUser("full empties a folder that cannot be removed itself, and keeps it", () => {
    const parent = fs.mkdtempSync(path.join(os.tmpdir(), "jht-reset-mount-"));
    const home = path.join(parent, "jht_home");
    fs.renameSync(homeWithProfile(), home);
    fs.chmodSync(parent, 0o555);
    try {
      const run = reset(home, "full");
      expect(run.stdout + run.stderr).toContain("Reset finished");
      expect(run.status).toBe(0);
      expect(fs.readdirSync(home)).toEqual([]);
    } finally {
      fs.chmodSync(parent, 0o755);
      fs.rmSync(parent, { recursive: true, force: true });
    }
  });

  for (const scope of ["creds", "full"]) {
    asUser(`${scope}: a file that resists is named, the rest goes, and the exit is an error, never the 20 of the wrapper`, () => {
      const home = homeWithProfile();
      const locked = path.join(home, "secrets", "linkedin-profile");
      fs.chmodSync(locked, 0o500);
      try {
        const run = reset(home, scope, undefined, { JHT_HOST_RESET_PROTOCOL: "1" });
        const out = run.stdout + run.stderr;
        expect(run.status).toBe(1);
        expect(out).toContain("NOT deleted: ~/.jht/secrets/");
        expect(out).toContain("The saved mail password, the Telegram tokens and the logins of the portals were NOT deleted either");
        expect(out).toContain("Reset not finished");
        expect(out).not.toContain("Reset finished");
        expect(out).not.toContain("Deleted: ~/.jht/secrets/");
        expect(fs.existsSync(path.join(locked, "Cookies"))).toBe(true);
        expect(fs.existsSync(path.join(home, "jht.config.json"))).toBe(false);
        expect(fs.existsSync(path.join(home, "credentials"))).toBe(false);
      } finally {
        fs.chmodSync(locked, 0o700);
        fs.rmSync(home, { recursive: true, force: true });
      }
    });
  }

  it("the question and the result are in the person's language, also after the file that says which is gone", () => {
    const home = homeWithProfile();
    fs.writeFileSync(path.join(home, "i18n-prefs.json"), JSON.stringify({ locale: "it" }));
    try {
      const run = reset(home, "full");
      expect(run.stdout + run.stderr).toContain("tutto quello che c'è in ~/.jht verrà cancellato per sempre");
      expect(run.stdout + run.stderr).toContain("Reset finito");
    } finally {
      fs.rmSync(home, { recursive: true, force: true });
    }
  });
});

describe("the sign-in of the AI provider", () => {
  const signin = fs.readFileSync(path.resolve(__dirname, "../../../shared/skills/provider_signin.py"), "utf-8");
  const closed = signin.slice(signin.indexOf("CREDENTIAL_FILES: dict"), signin.indexOf("# The names the config may hold"));
  const files = [...closed.matchAll(/"(\.[\w./-]+)"/g)].map((m) => m[1]);

  it("the list of the reset is the one of provider_signin.py", async () => {
    const { PROVIDER_SIGNIN_FILES } = await import("../../../cli/src/commands/reset.js");
    expect(files.length).toBeGreaterThan(10);
    expect([...PROVIDER_SIGNIN_FILES].sort()).toEqual([...files].sort());
  });

  it("creds removes it, names it, and leaves the rest of those folders", () => {
    const home = homeWithProfile();
    for (const file of files) {
      fs.mkdirSync(path.dirname(path.join(home, file)), { recursive: true });
      fs.writeFileSync(path.join(home, file), "synthetic");
    }
    fs.mkdirSync(path.join(home, ".pi", "agent", "sessions"), { recursive: true });
    fs.writeFileSync(path.join(home, ".pi", "agent", "sessions", "keep.jsonl"), "{}");
    fs.writeFileSync(path.join(home, "cloud.json"), "{}");
    try {
      const run = reset(home, "creds");
      expect(run.status).toBe(0);
      for (const file of files) expect(fs.existsSync(path.join(home, file)), file).toBe(false);
      expect(run.stdout).toContain("Deleted: ~/.jht/.pi/agent/auth.json");
      expect(fs.existsSync(path.join(home, ".pi", "agent", "sessions", "keep.jsonl"))).toBe(true);
      // the one credential it leaves is said, with the command that removes it
      expect(fs.existsSync(path.join(home, "cloud.json"))).toBe(true);
      expect(run.stdout).toContain("jht cloud disable");
    } finally {
      fs.rmSync(home, { recursive: true, force: true });
    }
  });
});
