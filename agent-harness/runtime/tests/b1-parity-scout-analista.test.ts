/**
 * B1 (the role parity suite), SCOUT and ANALISTA: the same commands
 * their skills give, run by the TUI script of this tree and by the tool the
 * API role gets, on twin databases — then the two compared (helpers/b1-twins).
 * Every difference that is meant is listed here with its reason; anything else
 * is red. The other roles are in the other `b1-parity-*` test files.
 */

import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { openJobsDb } from "../src/db/jobs-db.ts";
import { parityDiff, pipelineSeed, play, PYTHON_SKILLS, strictDiff, twins, type Step } from "./helpers/b1-twins.ts";

let root: string;
beforeEach(() => {
  root = mkdtempSync(join(tmpdir(), "jht-b1-"));
});
afterEach(() => {
  rmSync(root, { recursive: true, force: true });
});

/** Every step must have done its work on both sides: a scenario where both fail is two equal, empty databases. */
async function played(t: Parameters<typeof play>[0], steps: Step[]): Promise<void> {
  const answers = await play(t, steps);
  expect(answers.filter((a) => !a.tui || !a.api)).toEqual([]);
}

const SCOUT: Step[] = [
  // position-insert: a complete insert, as the skill writes it.
  ["scout-1", "db_insert.py", "db_insert", [
    "position", "--title", "Backend Developer", "--company", "Acme", "--url", "https://acme.example/jobs/2",
    "--location", "Milan, Italy", "--remote-type", "hybrid", "--source", "greenhouse", "--found-by", "scout-1",
    "--jd-text", "Build APIs.\nWith tests.", "--requirements", "Python, SQL",
    "--salary-declared-min", "40000", "--salary-declared-max", "50000",
  ]],
  // An empty currency: both sides store the default.
  ["scout-1", "db_insert.py", "db_insert", [
    "position", "--title", "SRE", "--company", "Hooli", "--url", "https://hooli.example/sre", "--found-by", "scout-1",
    "--salary-declared-currency", "",
  ]],
  // The scout's own new row, found to be a duplicate: excluded with a note.
  ["scout-1", "db_update.py", "db_update", ["position", "5", "--status", "excluded", "--notes", "EXCLUDED: [DUPLICATE] duplicate of #1 on another board"]],
];

const ANALISTA: Step[] = [
  // analista.md: the check of a new position, every field its skill fills.
  ["analista-1", "db_update.py", "db_update", [
    "position", "1", "--status", "checked", "--jd-summary", "**Junior SWE** in Milan, hybrid.", "--notes", "The saved listing supports this specific analysis decision. A verified change in the stated requirements could change it.",
    "--loc-city", "Milano", "--loc-region", "Lombardia", "--loc-country", "Italy", "--loc-country-code", "IT", "--loc-continent", "Europe",
    "--work-mode", "hybrid", "--work-country", "Italy", "--work-country-code", "IT",
    "--salary-estimated-min", "35000", "--salary-estimated-max", "45000", "--salary-estimated-currency", "EUR", "--salary-estimated-source", "manual",
    "--role-family", "Software Engineering", "--is-open", "true", "--last-open-check", "now", "--last-checked", "now", "--expires-at", "2026-12-31",
  ]],
  // office-geocoding, with its maintenance event.
  ["analista-1", "db_update.py", "db_update", [
    "position", "1", "--office-lat", "45.4642", "--office-lon", "9.19", "--office-address", "Via Roma 1, Milano",
    "--office-geocoded", "true", "--office-verified", "true", "--action", "geocode", "--outcome", "updated",
  ]],
  // JHT-T04: the level of the place. A street, with no number; then the older flag alone, which
  // says `address` (the coordinates are there) and is never turned back to a lower level by a `false`.
  ["analista-1", "db_update.py", "db_update", ["position", "1", "--location-precision", "street"]],
  ["analista-1", "db_update.py", "db_update", ["position", "1", "--office-verified", "true"]],
  ["analista-1", "db_update.py", "db_update", ["position", "1", "--office-verified", "false"]],
  // JHT-T45: the seniority the advert asks for, in the closed set; `none` says the advert states none.
  ["analista-1", "db_update.py", "db_update", ["position", "1", "--seniority-level", "senior"]],
  ["analista-1", "db_update.py", "db_update", ["position", "1", "--seniority-level", "none"]],
  ["analista-1", "db_update.py", "db_update", ["position", "1", "--seniority-level", "lead", "--notes", "SENIORITY_JD: lead\n\nThe saved listing supports this specific analysis decision. A verified change in the stated requirements could change it."]],
  // RULE-08: the company, and the highlights.
  ["analista-1", "db_insert.py", "db_insert", [
    "company", "--name", "Globex", "--website", "https://globex.example", "--hq-country", "DE", "--sector", "retail", "--size", "10k+",
    "--glassdoor-rating", "3.4", "--red-flags", "layoffs 2025", "--culture-notes", "large, slow", "--analyzed-by", "analista-1", "--verdict", "CAUTIOUS",
  ]],
  ["analista-1", "db_insert.py", "db_insert", ["highlight", "--position-id", "1", "--type", "pro", "--text", "Hybrid, two days in the office"]],
  ["analista-1", "db_insert.py", "db_insert", ["highlight", "--position-id", "1", "--type", "con", "--text", "Junior salary band"]],
  // A closed advert.
  ["analista-1", "db_update.py", "db_update", ["position", "2", "--status", "excluded", "--notes", "[SCADUTO] The saved listing is no longer available online. A working official listing would allow us to review it."]],
  // logo-extraction: the company's site, with its event.
  ["analista-1", "db_update.py", "db_update", ["company", "Acme", "--website", "https://www.acme.example", "--action", "website_fetch", "--outcome", "updated"]],
];

describe.skipIf(PYTHON_SKILLS === null)("B1 · SCOUT: the same inserts and updates, the same rows", () => {
  it("writes positions, transitions and its own exclusion as the TUI scripts do", async () => {
    const t = twins(root, pipelineSeed);
    await played(t, SCOUT);
    expect(strictDiff(t)).toEqual([]);
    expect(parityDiff(t)).toEqual({});
  });
});

describe.skipIf(PYTHON_SKILLS === null)("B1 · the same refusals, and the company the ANALISTA meets again", () => {
  it("JHT-T04: refuses a flag that contradicts the level on both sides, and writes nothing", async () => {
    const t = twins(root, pipelineSeed);
    const [refused] = await play(t, [["analista-1", "db_update.py", "db_update", [
      "position", "1", "--location-precision", "street", "--office-verified", "true", "--notes", "The saved listing supports this specific analysis decision. A verified change in the stated requirements could change it.",
    ]]]);
    expect(refused).toMatchObject({ tui: false, api: false });
    expect(strictDiff(t)).toEqual([]);
    for (const path of [t.tui, t.api]) {
      const db = openJobsDb(path);
      try {
        expect(db.prepare("SELECT notes, location_precision FROM positions WHERE id = 1").get()).toEqual({ notes: null, location_precision: null });
      } finally {
        db.close();
      }
    }
  });

  it("JHT-T45: refuses a seniority outside the closed set on both sides, and writes nothing", async () => {
    const t = twins(root, pipelineSeed);
    const [refused] = await play(t, [["analista-1", "db_update.py", "db_update", [
      "position", "1", "--seniority-level", "principal", "--notes", "The saved listing supports this specific analysis decision. A verified change in the stated requirements could change it.",
    ]]]);
    expect(refused).toMatchObject({ tui: false, api: false });
    expect(strictDiff(t)).toEqual([]);
    for (const path of [t.tui, t.api]) {
      const db = openJobsDb(path);
      try {
        expect(db.prepare("SELECT notes, seniority_level FROM positions WHERE id = 1").get()).toEqual({ notes: null, seniority_level: null });
      } finally {
        db.close();
      }
    }
  });

  it("JHT-T03: refuses `checked` without a place on both sides, and writes nothing", async () => {
    const t = twins(root, pipelineSeed);
    const [refused] = await play(t, [["analista-1", "db_update.py", "db_update", [
      "position", "2", "--status", "checked", "--notes", "The saved listing supports this specific analysis decision. A verified change in the stated requirements could change it.", "--loc-city", "",
    ]]]);
    expect(refused).toMatchObject({ tui: false, api: false });
    expect(strictDiff(t)).toEqual([]);
    for (const path of [t.tui, t.api]) {
      const db = openJobsDb(path);
      try {
        expect(db.prepare("SELECT status, notes, location_precision FROM positions WHERE id = 2").get()).toEqual({ status: "new", notes: null, location_precision: null });
        expect(db.prepare("SELECT COUNT(*) AS n FROM position_state_transitions").get()).toEqual({ n: 0 });
      } finally {
        db.close();
      }
    }
  });

  it("JHT-T03: promotes with a place and writes the first level the same way on both sides", async () => {
    const t = twins(root, pipelineSeed);
    await played(t, [
      // a city (and the country): `city`
      ["analista-1", "db_update.py", "db_update", ["position", "1", "--status", "checked", "--loc-city", "Milano", "--loc-country", "Italy", "--notes", "The saved listing supports this specific analysis decision. A verified change in the stated requirements could change it."]],
      // fully remote with no country passes: `remote`
      ["analista-1", "db_update.py", "db_update", ["position", "2", "--status", "checked", "--work-mode", "remote", "--notes", "The saved listing supports this specific analysis decision. A verified change in the stated requirements could change it."]],
      // a row that is already `checked` (3) is not asked for a place again, and gets no level
      ["analista-1", "db_update.py", "db_update", ["position", "3", "--notes", "The saved listing supports this specific analysis decision. A verified change in the stated requirements could change it."]],
    ]);
    expect(strictDiff(t)).toEqual([]);
    for (const path of [t.tui, t.api]) {
      const db = openJobsDb(path);
      try {
        expect(db.prepare("SELECT id, status, location_precision FROM positions WHERE id <= 3 ORDER BY id").all()).toEqual([
          { id: 1, status: "checked", location_precision: "city" },
          { id: 2, status: "checked", location_precision: "remote" },
          { id: 3, status: "checked", location_precision: null },
        ]);
      } finally {
        db.close();
      }
    }
  });

  it("JHT-T03: a country alone is a place, and its level is `country`, the same way on both sides", async () => {
    const t = twins(root, pipelineSeed);
    await played(t, [["analista-1", "db_update.py", "db_update", ["position", "2", "--status", "checked", "--loc-country", "Germany", "--notes", "The saved listing supports this specific analysis decision. A verified change in the stated requirements could change it."]]]);
    expect(strictDiff(t)).toEqual([]);
    for (const path of [t.tui, t.api]) {
      const db = openJobsDb(path);
      try {
        expect(db.prepare("SELECT status, location_precision FROM positions WHERE id = 2").get()).toEqual({ status: "checked", location_precision: "country" });
      } finally {
        db.close();
      }
    }
  });

  it("skips a duplicate advert on both sides, and writes nothing", async () => {
    const t = twins(root, pipelineSeed);
    const [dup] = await play(t, [["scout-1", "db_insert.py", "db_insert", ["position", "--title", "SWE", "--company", "Acme", "--url", "https://acme.example/jobs/1"]]]);
    expect(dup).toMatchObject({ tui: false, api: false });
    expect(strictDiff(t)).toEqual([]);
  });

  it("B1-T1: accepts the second position's company on both sides, keeping its id, its links and what it was not told", async () => {
    // It was `INSERT OR REPLACE INTO companies` on both sides: a delete and an insert, which the
    // foreign key refused as soon as a position pointed at the company — the ANALISTA's second
    // position of a company it already knew. Now an upsert on the name: the row stays, with its id.
    const t = twins(root, (db) => {
      pipelineSeed(db);
      db.prepare("UPDATE companies SET website = 'https://acme.example', logo = 'acme.png', logo_source = 'site', logo_fetched = 1 WHERE id = 1").run();
    });
    const [company] = await play(t, [["analista-1", "db_insert.py", "db_insert", [
      "company", "--name", "Acme", "--sector", "software", "--verdict", "GO", "--analyzed-by", "analista-1",
    ]]]);
    expect(company).toMatchObject({ tui: true, api: true, apiSaid: "Company inserted/updated: Acme (ID: 1)" });
    for (const path of [t.tui, t.api]) {
      const db = openJobsDb(path);
      try {
        expect(db.prepare("SELECT id, name, website, sector, verdict, logo, logo_source, logo_fetched FROM companies").all()).toEqual([
          { id: 1, name: "Acme", website: "https://acme.example", sector: "software", verdict: "GO", logo: "acme.png", logo_source: "site", logo_fetched: 1 },
        ]);
        expect(db.prepare("SELECT id FROM positions WHERE company_id = 1").all()).toEqual([{ id: 1 }]);
      } finally {
        db.close();
      }
    }
    expect(strictDiff(t)).toEqual([]);
  });
});

describe.skipIf(PYTHON_SKILLS === null)("B1 · the position the SCOUT inserts before its company is linked when the ANALISTA creates it", () => {
  it("links it on both sides, and the company's update gathers one left unlinked", async () => {
    // A position linked itself only at its own insert (resolve_company_id): inserted before the company, it kept
    // company_id NULL for good (rounds of 16-17/11). Now the company's insert and update link the positions of its name.
    const t = twins(root, pipelineSeed);
    await played(t, [
      ["scout-1", "db_insert.py", "db_insert", ["position", "--title", "Data Engineer", "--company", "Vandelay", "--url", "https://vandelay.example/jobs/11", "--found-by", "scout-1"]],
      ["analista-1", "db_insert.py", "db_insert", ["company", "--name", "Vandelay", "--sector", "software", "--analyzed-by", "analista-1"]],
    ]);
    for (const path of [t.tui, t.api]) {
      const db = openJobsDb(path);
      try {
        expect(db.prepare("SELECT p.company_id = c.id AS linked FROM positions p JOIN companies c ON c.name = 'Vandelay' WHERE p.company = 'Vandelay'").all()).toEqual([{ linked: 1 }]);
        db.prepare("UPDATE positions SET company_id = NULL WHERE company = 'Vandelay'").run();
      } finally {
        db.close();
      }
    }
    await played(t, [["analista-1", "db_update.py", "db_update", ["company", "Vandelay", "--size", "50-200"]]]);
    for (const path of [t.tui, t.api]) {
      const db = openJobsDb(path);
      try {
        expect(db.prepare("SELECT COUNT(*) AS n FROM positions WHERE company = 'Vandelay' AND company_id IS NOT NULL").get()).toEqual({ n: 1 });
      } finally {
        db.close();
      }
    }
    expect(strictDiff(t)).toEqual([]);
  });
});

describe.skipIf(PYTHON_SKILLS === null)("B1 · a legal form at the end of the name does not keep the position unlinked", () => {
  it("links «Initrode S.p.a.» to «Initrode» on both sides, at the company's insert and at the position's", async () => {
    // A test round left two agencies with their companies row and their positions unlinked: the ad said «S.p.a.».
    const t = twins(root, pipelineSeed);
    await played(t, [
      ["scout-1", "db_insert.py", "db_insert", ["position", "--title", "Data Engineer", "--company", "Initrode S.p.a.", "--url", "https://initrode.example/jobs/1", "--found-by", "scout-1"]],
      ["analista-1", "db_insert.py", "db_insert", ["company", "--name", "Initrode", "--sector", "software", "--analyzed-by", "analista-1"]],
      ["scout-1", "db_insert.py", "db_insert", ["position", "--title", "Site Reliability Engineer", "--company", "INITRODE SRL", "--url", "https://initrode.example/jobs/2", "--found-by", "scout-1"]],
    ]);
    for (const path of [t.tui, t.api]) {
      const db = openJobsDb(path);
      try {
        expect(db.prepare("SELECT COUNT(*) AS n FROM positions p JOIN companies c ON c.id = p.company_id WHERE c.name = 'Initrode'").get()).toEqual({ n: 2 });
      } finally {
        db.close();
      }
    }
    expect(strictDiff(t)).toEqual([]);
  });
});

describe.skipIf(PYTHON_SKILLS === null)("B1 · ANALISTA: the same check, geocoding, company and highlights, the same rows", () => {
  it("writes positions, companies, highlights, transitions and maintenance events as the TUI scripts do", async () => {
    const t = twins(root, pipelineSeed);
    await played(t, ANALISTA);
    expect(strictDiff(t)).toEqual([]);
    expect(parityDiff(t)).toEqual({});
  });
});

describe.skipIf(PYTHON_SKILLS === null)("B1 · SCOUT coordination (scout_coord), a difference that is meant", () => {
  it("resets only the caller's split on the API side; the TUI's reset archives every scout's", async () => {
    const t = twins(root, (db) => {
      pipelineSeed(db);
      // A split left by a crashed team: scout-3 is not coming back.
      db.prepare("INSERT INTO scout_coordination (scout, cerchi, fonti, started_at) VALUES (?, ?, ?, ?)").run("scout-3", "3", "lever", "2026-09-27 10:00:00");
    });
    await played(t, [
      ["scout-1", "scout_coord.py", "scout_coord", ["reset"]],
      ["scout-1", "scout_coord.py", "scout_coord", ["assign", "scout-1", "--cerchi", "1,2", "--fonti", "linkedin,greenhouse"]],
    ]);
    // The only difference: the stale split is archived by the TUI reset, and stays live on the API side.
    expect(strictDiff(t).map((d) => d.replace(/"[0-9-]+T?[0-9:. ]+"/g, "<moment>"))).toEqual([
      "scout_coordination#1.superseded_at: TUI <moment> · API null",
    ]);
  });
});
