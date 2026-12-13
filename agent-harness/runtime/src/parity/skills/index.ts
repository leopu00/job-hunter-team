/**
 * The Python skills a product role runs as native tools, keyed by the skill
 * that names them in `agents/<role>/skills.list`.
 *
 * A role gets a tool only when it lists the skill: a tool is a schema in every
 * request, and a role that never coordinates Scouts should not pay for
 * `scout_coord` on each call.
 */

import { join } from "node:path";

import { EnrichmentPolicy } from "../../db/enrichment-policy.ts";
import type { Database } from "../../db/jobs-db.ts";
import { dbPolicyFor, roleOf } from "../../db/role-policy.ts";
import { createDbTools } from "../../db/tools.ts";
import type { ToolHandler } from "../../tools/registry.ts";
import { createApplicationAnswersTool, createApplyGateTool, createBrokerNotary, createCvLayoutHold } from "./closer.ts";
import { createEmailMonitorTool } from "./email-monitor.ts";
import { createFeedbackQueryTool } from "./feedback-query.ts";
import { createCaptainTools } from "./captain.ts";
import { createMaintainerTools } from "./maintainer.ts";
import { createDeadlineExtractTool } from "./deadline-extract.ts";
import { createDoctorTools } from "./doctor.ts";
import { createEnrichmentPolicyTool } from "./enrichment-policy.ts";
import { createLogoFetchTool } from "./logo-fetch.ts";
import { createRecheckLivenessTool } from "./recheck-liveness.ts";
import { createRenderPdfTool } from "./render-pdf.ts";
import { createValidateProfileTool } from "./validate-profile.ts";
import { createProfileFlagTool } from "./profile-flag.ts";
import { createRoleRegistryTool } from "./role-registry.ts";
import { createSaveReviewTool } from "./review.ts";
import { createSafeFetchTool } from "./safe-fetch.ts";
import { createSentinelTools } from "./sentinel.ts";
import { createSalaryEstimateTool } from "./salary-estimate.ts";
import { createScoutCoordTool } from "./scout-coord.ts";
import { createTicketTool } from "./ticket.ts";
import type { HubClient } from "../../hub/client.ts";
import { SafeHttpsClient } from "../../../../../api-worker/src/safe-http.ts";

/** The team database, opened by the runtime. No tool chooses the file. */
export interface JobsDbHandle {
  open: () => Database;
  path: string;
}

export interface SkillToolsOptions {
  /** Skill names from `skills.list`. */
  skills: string[];
  /** The agent the tools act for: `scout-1`. */
  agent: string;
  jobsDb?: JobsDbHandle | undefined;
  /** `$JHT_HOME`, as the scripts read it. */
  jhtHome?: string | undefined;
  /** Where `scout-dedup.log` goes: the runtime's logs, not the person's JHT home. */
  dedupLog?: string | undefined;
  /** The person's profile folder: `db_insert score` checks `candidate_profile.yml` there first. */
  profileDir?: string | undefined;
  /** The runtime's state root: the salary cache is read from `<stateDir>/cache/`. */
  stateDir?: string | undefined;
  /**
   * The deliverables folder (`JHT_API_USER_DIR`): what `render_pdf` reads and
   * writes, and where the Critic's verdict goes (`critiche/`, T33).
   */
  userDir?: string | undefined;
  /** With a hub, the verdict is written there, by a user of its own (T34). */
  hub?: HubClient | undefined;
  /**
   * More folders a CV the CLOSER's gate measures may live in, beside the JHT
   * home and `userDir`: the hub's deliverables, which the hub does not pass as
   * `userDir` (that would move the review tools onto it).
   */
  cvDirs?: readonly string[] | undefined;
  /** Where a relative path a tool is given resolves: the role's home. */
  workdir?: string | undefined;
  /**
   * The team's spend ledger (`JHT_API_LEDGER`), when the run has one: the
   * DOTTORE's analytics counts the runs of a window off it. A mock run has no
   * ledger, and then the analytics has nothing to count — which is the answer,
   * not a failure (T41).
   */
  ledger?: string | undefined;
  /** Test seam for the network tools: a scripted resolver and transport. */
  client?: SafeHttpsClient;
}

/**
 * Scripts a role's prompt runs without a skill that lists them (analista.md
 * RULE-15 tickets, step 5 deadlines, step 8 categories): the role gets them.
 */
const ROLE_SCRIPTS: Readonly<Record<string, readonly string[]>> = {
  analista: ["ticket", "role_registry", "deadline_extract"],
  // B1-T2: a rescore ticket goes to a SCORER (capitano.md C-15, [RESCORE-TICKET]), which
  // touches and resolves it with ticket.py; its skills.list has no skill that names the script.
  scorer: ["ticket"],
  // T21: capitano.md C-06 reads the person's standing orders at every wake; the enrichment
  // policy is its to show (`set` is refused here: the profile is read-only), and the
  // email check of C-17 runs without the skill listed; C-15 drains the ticket queue, C-17 merges categories.
  capitano: ["team_directives", "enrichment_policy", "email_monitor", "ticket", "role_registry", "apply_gate"],
  // T25: the CRITICO lists no database skill, and its prompt reads the application it was
  // asked to review and the team's recent activity (critico.md, communication section).
  critico: ["db_query"],
  // T37: the SENTINELLA's prompt drains the bridge mailbox at the start of the turn and
  // reads the person's spending derogation before a daily brake (S-10). Neither is in its
  // `skills.list`: the mailbox became its own in the push→pull change of 2026-06-25, and
  // `burn_intent` is quoted in the prompt itself.
  sentinella: ["bridge_mailbox", "burn_intent"],
  // T41: the MANTENITORE's sweep runs `tool_health.py` from the skill's allowed-tools,
  // not from `skills.list`, and its logbook is a path in the prompt rather than a script.
  mantenitore: ["tool_health", "maintainer_logbook"],
};

/** The script→tool overrides a role's text is rewritten with: whose tool a script is, for this role. */
export function scriptOverrides(skills: readonly string[]): Record<string, string> {
  // office-geocoding needs safe_fetch's own flags (--user-agent for Nominatim, --status).
  return skills.includes("office-geocoding") ? { "safe_fetch.py": "safe_fetch" } : {};
}

export function createSkillTools(options: SkillToolsOptions): ToolHandler[] {
  const listed = new Set(options.skills);
  const tools: ToolHandler[] = [];
  const db = options.jobsDb;
  if (db && listed.has("scout-coord")) tools.push(createScoutCoordTool({ agent: options.agent, db: db.open, dbPath: db.path }));
  if (db && listed.has("feedback-query")) tools.push(createFeedbackQueryTool({ db: db.open, jhtHome: options.jhtHome }));
  const scripts = new Set(ROLE_SCRIPTS[roleOf(options.agent)] ?? []);
  if (listed.has("email-monitor") || scripts.has("email_monitor")) tools.push(createEmailMonitorTool({ jhtHome: options.jhtHome }));
  // The enrichment policy lives in the person's profile; without it, the care-mode work is off.
  const policy = options.profileDir ? new EnrichmentPolicy(options.profileDir) : undefined;
  // T6: the DB skills. A role whose prompt inserts something other than a position gets
  // db_insert even without the skill listed (the ANALISTA's companies, RULE-08); scout_dedup
  // only with a position insert, which the check always precedes.
  if (db) {
    const inserts = dbPolicyFor(options.agent).insert;
    const wanted = new Set<string>();
    if (listed.has("db-query") || scripts.has("db_query")) wanted.add("db_query");
    if (listed.has("db-insert") || inserts.some((e) => e !== "position")) wanted.add("db_insert");
    if (listed.has("db-insert") && inserts.includes("position")) wanted.add("scout_dedup");
    if (listed.has("db-update")) wanted.add("db_update");
    const dbTools = createDbTools({
      db: db.open,
      agent: options.agent,
      ...(options.dedupLog ? { dedupLog: options.dedupLog } : {}),
      ...(options.profileDir ? { profilePath: join(options.profileDir, "candidate_profile.yml") } : {}),
      ...(policy ? { policy } : {}),
    });
    tools.push(...dbTools.filter((t) => wanted.has(t.spec.name)));
  }
  // T41: the MANTENITORE measures this box and writes one line per round, in the
  // team's folder — the captain's diary's own root, never the person's profile.
  if (scripts.has("tool_health")) {
    tools.push(...createMaintainerTools({ teamDir: join(options.stateDir ?? options.jhtHome ?? ".", "team") }));
  }
  // T14: the ANALISTA's scripts.
  const client = options.client ?? new SafeHttpsClient();
  if (listed.has("recheck-liveness")) tools.push(createRecheckLivenessTool({ client }));
  if (listed.has("office-geocoding")) tools.push(createSafeFetchTool({ client }));
  if (scripts.has("deadline_extract")) tools.push(createDeadlineExtractTool());
  if (db) {
    if (scripts.has("ticket")) tools.push(createTicketTool({ db: db.open, agent: options.agent }));
    if (scripts.has("role_registry")) tools.push(createRoleRegistryTool({ db: db.open, agent: options.agent }));
    if (listed.has("salary-estimate")) {
      tools.push(
        createSalaryEstimateTool({ db: db.open, ...(options.stateDir ? { cacheFile: join(options.stateDir, "cache", "salary_estimates.json") } : {}) }),
      );
    }
    if (listed.has("logo-extraction")) tools.push(createLogoFetchTool({ db: db.open, client, policy }));
  }
  // T33: the review loop runs in-process, so the Critic is a subagent with the Writer's
  // tools and the Writer's uid. The verdict still has to reach the person, and it does not
  // travel through the file tools: they refuse `critiche/` to the Writer, and must keep
  // refusing it — otherwise the reviewed could rewrite its own review.
  // The company that names the file is read from the row: with a hub it reads it,
  // here the database does. Without either there is nothing to name the file with.
  if (options.userDir && (options.hub || db) && ["scrittore", "critico"].includes(roleOf(options.agent))) {
    tools.push(
      createSaveReviewTool({
        userDir: options.userDir,
        ...(db ? { db: db.open } : {}),
        ...(options.hub ? { hub: options.hub } : {}),
      }),
    );
  }
  // T37: the SENTINELLA's two file-only reads. Both live under the team's home, so a run
  // without one has nothing to read and says so, as the scripts do.
  if (scripts.has("bridge_mailbox") || scripts.has("burn_intent")) {
    tools.push(...createSentinelTools({ jhtHome: options.jhtHome ?? join(options.stateDir ?? ".", "jht") }));
  }
  // T39: the CLOSER's gate and its answers. `apply-authorization` is the skill that runs the
  // gate, `apply-flow` the one whose allowed-tools name the answers, and only the CLOSER lists
  // them. Both need the database: its queue is the positions the person flagged, its answers a
  // table of it. The consent is the person's config under their JHT home, as the scripts read it.
  // The CAPITANO reads the same gate, and only reads it: capitano.md runs
  // `apply_gate.py queue` to decide whether a CLOSER is worth spawning at all.
  // The tool is read-only by construction (no slot is reserved, nothing is sent),
  // so the second reader costs nothing — and without it the CAPITANO's prompt
  // would name a tool it does not have.
  if (db && (listed.has("apply-authorization") || listed.has("apply-flow") || scripts.has("apply_gate"))) {
    const jhtHome = options.jhtHome ?? join(options.stateDir ?? ".", "jht");
    // T39, piece three: the CV's layout is measured, where the box has poppler, so the queue
    // can be READY — without a check every CV is `cv_pdf_check_unavailable` and the CLOSER
    // never reaches the send it has to refuse. The CV is read only from the team's home and
    // its deliverables: its path is a column, and a column is not a fence (closer.ts, resolveFile).
    // The CV folders only: the deliverables' `cv/`, where the SCRITTORE renders,
    // and the hub's own (the JHT home holds the person's credentials).
    const cvRoots = [...(options.userDir ? [join(options.userDir, "cv")] : []), ...(options.cvDirs ?? [])];
    const closer = { db: db.open, jhtHome, profileDir: options.profileDir ?? join(jhtHome, "profile"), cvRoots, cvLayout: createCvLayoutHold(), notary: createBrokerNotary(), ...(process.env["JHT_USER_TZ"] ? { userTz: process.env["JHT_USER_TZ"] } : {}) };
    if (listed.has("apply-authorization") || scripts.has("apply_gate")) tools.push(createApplyGateTool(closer));
    if (listed.has("apply-flow")) tools.push(createApplicationAnswersTool(closer));
  }
  // T41, the DOTTORE: what is left of it here (the MASTER's four rows, 23/09). The
  // retrospective's numbers and its journal come with `session-refresh`, which is the
  // skill that ran the analytics; the CV reconciliation with its own skill. The other
  // seven skills of this role are gone by construction, each declared in docs/parity.md:
  // there are no panes to unblock, no session to age and no context that bloats.
  if (db && (listed.has("session-refresh") || listed.has("cv-disk-audit"))) {
    const jhtHome = options.jhtHome ?? join(options.stateDir ?? ".", "jht");
    const doctor = createDoctorTools({
      db: db.open,
      agent: options.agent,
      jhtHome,
      ...(options.ledger ? { ledger: options.ledger } : {}),
      // The same CV folders the CLOSER's gate measures: the deliverables' `cv/` and the
      // hub's own. Never the JHT home, which holds the person's credentials (T39-3).
      cvRoots: [...(options.userDir ? [join(options.userDir, "cv")] : []), ...(options.cvDirs ?? [])],
    });
    const want = (name: string) => (name === "cv_disk_audit" ? listed.has("cv-disk-audit") : listed.has("session-refresh"));
    tools.push(...doctor.filter((t) => want(t.spec.name)));
  }
  if ((listed.has("logo-extraction") || scripts.has("enrichment_policy")) && policy) tools.push(createEnrichmentPolicyTool(policy));
  // T38: the ASSISTENTE writes the person's profile, and its rule A-02 says
  // every write is followed by this validation. `profile-schema` is the
  // canonical schema, `profile-yaml` the write-and-validate loop: either one
  // names the validator.
  if ((listed.has("profile-schema") || listed.has("profile-yaml")) && options.profileDir) {
    tools.push(createValidateProfileTool({
        profileDir: options.profileDir,
        workdir: options.workdir ?? options.profileDir,
        ...(options.jhtHome ? { jhtHome: options.jhtHome } : {}),
      }));
  }
  // The ASSISTENTE's two flags (ready.flag, welcomed.flag). Its bash runs in the kernel
  // sandbox, which does not let it write the person's profile: without this tool the
  // flag could not be removed at all. Only this role, the one allowed to write there.
  if (roleOf(options.agent) === "assistente" && options.profileDir) tools.push(createProfileFlagTool({ profileDir: options.profileDir }));
  // T30: the CV's PDF. The renderer is a tool and never a shell command — its
  // arguments are the runtime's. Only the SCRITTORE lists the skill.
  if (listed.has("cv-structure") && options.userDir) {
    tools.push(createRenderPdfTool({ userDir: options.userDir, agent: options.agent, workdir: options.workdir ?? options.userDir }));
  }
  // T21, the CAPITANO's own scripts. Its diary is the team's state, in the runtime's
  // state root: never the person's profile, which the runtime mounts read-only.
  if (listed.has("format-time") || listed.has("captain-diary") || scripts.has("team_directives")) {
    const captain = createCaptainTools({
      teamDir: join(options.stateDir ?? options.jhtHome ?? ".", "team"),
      ...(options.profileDir ? { profileDir: options.profileDir } : {}),
      // The zone the TUI's format_time.py reads first; host.env is the host's, not mounted here.
      ...(process.env["JHT_USER_TZ"] ? { userTz: process.env["JHT_USER_TZ"] } : {}),
      ...(db && scripts.has("team_directives") ? { db: db.open } : {}),
    });
    const want = (name: string) =>
      (name === "format_time" && listed.has("format-time")) || (name === "captain_diary" && listed.has("captain-diary")) || (name === "team_directives" && scripts.has("team_directives"));
    tools.push(...captain.filter((t) => want(t.spec.name)));
  }
  return tools;
}
