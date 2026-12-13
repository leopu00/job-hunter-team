/**
 * The daily cap counts the days of the person, not the ones of the machine.
 *
 * A container runs in UTC: with SQLite's 'localtime' the day of a person in New York started at 19:00, and ten sends of the
 * afternoon did not count against ten more in the evening. The zone is the one chosen at the setup (`JHT_USER_TZ`), as
 * `format_time.user_day` reads it for the script; the two are compared on the same data in parity-closer-tools.test.ts.
 */

import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import { userDay } from "../src/parity/skills/closer.ts";
import { RUNTIME } from "./helpers/python-skills.ts";

const day = (at: string, userTz: string) => userDay(new Date(at), { profileDir: "", userTz });

describe("the day of the daily cap", () => {
  it("is the one of the person, on both sides of UTC", () => {
    // 20:00 of the 14th in New York is already the 15th in UTC; 00:30 of the 15th in Rome is still the 14th.
    expect(day("2026-12-15T01:00:00Z", "America/New_York")).toBe("2026-12-14");
    expect(day("2026-12-15T05:00:00Z", "America/New_York")).toBe("2026-12-15");
    expect(day("2026-12-14T23:30:00Z", "Europe/Rome")).toBe("2026-12-15");
    expect(day("2026-12-14T23:30:00Z", "UTC")).toBe("2026-12-14");
  });

  it("falls back to UTC for a zone that does not exist", () => {
    expect(day("2026-12-14T23:30:00Z", "Nowhere/Land")).toBe("2026-12-14");
  });

  it("leaves no machine day in the count, in the port and in the script", () => {
    const port = readFileSync(join(RUNTIME, "src", "parity", "skills", "closer.ts"), "utf8");
    const script = readFileSync(join(RUNTIME, "..", "..", "shared", "skills", "apply_gate.py"), "utf8");
    for (const source of [port, script]) expect(source).not.toContain("date('now', 'localtime')");
  });
});
