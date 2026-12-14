/** The integrations page never says that JHT applies on LinkedIn, and never looks for a LinkedIn password. */
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterAll, describe, expect, it, vi } from "vitest";

const home = mkdtempSync(join(tmpdir(), "jht-integrations-linkedin-"));
process.env.JHT_HOME = home;
vi.mock("@/lib/auth", () => ({ requireAuth: vi.fn(async () => null) }));
const { GET } = await import("@/app/api/integrations/route");

async function linkedin() {
  const body = await (await GET()).json();
  return body.integrations.find((item: { id: string }) => item.id === "linkedin");
}

afterAll(() => {
  vi.unstubAllEnvs();
  rmSync(home, { recursive: true, force: true });
});

describe("LinkedIn in the integrations", () => {
  it("says the person applies, and a saved password of before counts for nothing", async () => {
    vi.stubEnv("LINKEDIN_EMAIL", "candidate@example.invalid");
    vi.stubEnv("LINKEDIN_PASS", "not-a-real-one");
    mkdirSync(join(home, "credentials"), { recursive: true });
    writeFileSync(join(home, "credentials", "linkedin.json"), "{}");
    const entry = await linkedin();
    expect(entry.description).not.toMatch(/automatic/i);
    expect(entry.description).toContain("la invii sempre tu");
    expect(entry.status).toBe("disconnected");
  });

  it("shows the session made by hand, which only reads the postings", async () => {
    const profile = join(home, "secrets", "linkedin-profile", "Default");
    mkdirSync(profile, { recursive: true });
    writeFileSync(join(profile, "Cookies"), "");
    expect((await linkedin()).status).toBe("configured");
  });
});
