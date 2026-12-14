// The pause of the brake of pi on the budget of the person (JHT-T322), as jht doctor, jht team status and jht team start say it:
// the budget spent, the period over, the pace (resumes by itself, or not before the end). Synthetic flags in made-up homes.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, utimesSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

process.env.JHT_LANG = 'en';
const awaitedModule = await import('../src/lib/budget-pause.js');
const { budgetPause, budgetPauseText, whenOf } = awaitedModule;
const { say, show } = await import('../src/lib/texts.js');
const JHT = fileURLToPath(new URL('../bin/jht.js', import.meta.url));

function home(flag) {
  const root = mkdtempSync(join(tmpdir(), 'jht-budget-pause-'));
  mkdirSync(join(root, 'logs'));
  if (flag !== undefined) writeFileSync(join(root, 'logs', 'daily-halt.flag'), typeof flag === 'string' ? flag : JSON.stringify(flag));
  return root;
}
const cap = (over) => ({ reason: 'pi_spend_cap', pi_spend_cap: { spent: 4.93, ceiling: 5, budget_usd: 5, ends_at: '2026-11-16T08:00:00+01:00', resumes_at: null, ...over } });
// 22:30 in Rome
const NOW = new Date('2026-11-15T21:30:00Z');
const text = (flag, language = 'en') => { const t = budgetPauseText({ home: home(flag), now: NOW }); return t && show(t, language); };

test('the budget spent and the period over: what was spent, and the way on is a new budget', () => {
  assert.equal(text(cap({ why: 'budget' })), 'The team is paused: it spent $4.93 of its budget of $5.00. To go on, set a new budget with: jht budget set');
  assert.equal(text(cap({ why: 'budget' }), 'it'), 'La squadra è in pausa: ha speso 4.93 $ del suo budget di 5.00 $. Per andare avanti metti un nuovo budget con: jht budget set');
  assert.equal(text(cap({ why: 'period', spent: 3.1 })), 'The team is paused: the period of its budget ended at 16/11 8:00 ($3.10 of $5.00 spent). To go on, set a new budget with: jht budget set');
});

test('the pace: it resumes by itself at the hour the brake says, in the zone the brake wrote; or it does not before the end', () => {
  assert.equal(text(cap({ why: 'pace', spent: 2.4, ceiling: 2.1, resumes_at: '2026-11-15T23:10:00+01:00' })),
    'The team is paused to spread its budget over the period ($2.40 spent, $2.10 planned so far): it resumes by itself at 23:10.');
  assert.match(text(cap({ why: 'pace', spent: 2.4, ceiling: 2.1, resumes_at: null })), /does not resume before the period ends at 16\/11 8:00\. To go on, set a new budget/);
  assert.equal(whenOf('2026-11-16T03:10:00+01:00', NOW), '16/11 3:10');
  assert.equal(whenOf('2026-11-15T23:59:00+01:00', NOW), '23:59');
  assert.equal(whenOf('not a date', NOW), null);
});

test('no flag, a flag of another brake (the daily cap, the old ceiling in eur, the credit), a broken flag: no pause of the budget', () => {
  assert.equal(budgetPause({ home: home() }), null);
  assert.equal(budgetPause({ home: home({ reason: 'daily-cap', pct: 101 }) }), null);
  for (const why of ['eur', 'tokens', 'credit']) assert.equal(budgetPause({ home: home(cap({ why })) }), null, why);
  assert.equal(budgetPause({ home: home('{ not json') }), null);
});

test('every text of the pause is in English and in Italian', () => {
  for (const key of ['budget.paused_budget', 'budget.paused_period', 'budget.paused_pace', 'budget.paused_pace_late']) {
    assert.notEqual(say(key, {}, 'en'), key);
    assert.notEqual(say(key, {}, 'it'), say(key, {}, 'en'), key);
  }
});

test('jht doctor says the pause of the budget with the way on, and nothing when the team is not paused on it', () => {
  const doctor = (root) => spawnSync(process.execPath, [JHT, 'doctor'], { encoding: 'utf8', timeout: 60_000,
    env: { ...process.env, JHT_HOME: root, JHT_LANG: 'en', NO_COLOR: '1' } }).stdout;
  assert.match(doctor(home(cap({ why: 'budget' }))), /The team is paused: it spent \$4\.93 of its budget of \$5\.00\. To go on, set a\s+new budget with: jht budget set/);
  assert.doesNotMatch(doctor(home()), /paused/);
});

test('a budget of a duration counts from the first Scout: «it went to the onboarding» is never said for it (JHT-T345b)', () => {
  const { onboardingSpendText } = awaitedModule;
  const root = home();
  mkdirSync(join(root, 'state'));
  writeFileSync(join(root, 'state', 'budget-start.json'), JSON.stringify({ saved_at: '2026-11-16T09:00:00.000Z', starts_at: '2026-11-16T09:20:00.000Z', spent_before_usd: 1.71 }));
  writeFileSync(join(root, 'jht.config.json'), JSON.stringify({ team: { budget: { usd: 2, duration_minutes: 1440, saved_at: '2026-11-16T09:00:00.000Z', set_by: 'setup' } } }));
  assert.equal(onboardingSpendText({ home: root }), null);
  const config = join(root, 'jht.config.json');
  const ofDuration = readFileSync(config, 'utf8');
  writeFileSync(config, JSON.stringify({ team: { budget: { usd: 2, saved_at: '2026-11-16T09:00:00.000Z', set_by: 'setup' } } }));
  assert.match(show(onboardingSpendText({ home: root }), 'en'), /went to the onboarding and the Captain before the Scouts/);
  writeFileSync(config, ofDuration);
  assert.equal(onboardingSpendText({ home: home() }), null, 'no file');
  const doctor = spawnSync(process.execPath, [JHT, 'doctor'], { encoding: 'utf8', timeout: 60_000, env: { ...process.env, JHT_HOME: root, JHT_LANG: 'en', NO_COLOR: '1' } }).stdout;
  assert.doesNotMatch(doctor, /went to the onboarding/);
});

test('whenOf names the zone of the person after the time', async () => {
  const { whenOf } = await import('../src/lib/budget-pause.js');
  const now = new Date('2026-11-16T10:00:00Z');
  assert.equal(whenOf('2026-11-16T14:26:00+01:00', now, 'Europe/Rome'), '14:26 (Europe/Rome)');
  assert.equal(whenOf('2026-11-17T08:00:00+01:00', now, 'Europe/Rome'), '17/11 8:00 (Europe/Rome)');
  assert.equal(whenOf('2026-11-16T14:26:00+01:00', now), '14:26');
});

test('localTimeZone reads JHT_USER_TZ from host.env when the variable is not set', async () => {
  const { localTimeZone } = await import('../src/lib/local-tz.js');
  const home = mkdtempSync(join(tmpdir(), 'jht-tz-'));
  writeFileSync(join(home, 'host.env'), 'JHT_LANG=it\nJHT_USER_TZ=Europe/Rome\n');
  assert.equal(localTimeZone({}, home), 'Europe/Rome');
  assert.equal(localTimeZone({ JHT_USER_TZ: 'America/Sao_Paulo' }, home), 'America/Sao_Paulo');
});

test('the zone read from jht.config.json is printed only when it is a plain zone name', () => {
  const asked = (timezone) => {
    const root = home(cap({ why: 'pace', resumes_at: '2026-11-16T03:10:00+01:00' }));
    writeFileSync(join(root, 'jht.config.json'), JSON.stringify({ team: { budget: { timezone } } }));
    return show(budgetPauseText({ home: root, now: NOW }), 'en');
  };
  assert.match(asked('Europe/Rome'), /\(Europe\/Rome\)/);
  for (const bad of ['Europe/Rome\u001b[31m', 'Rome; rm -rf', 'a b', 'x\ny']) assert.match(asked(bad), /it resumes by itself at 16\/11 3:10\.$/);
});

// The setup saves the new budget and goes on to start the team: the flag of the OLD period is still there until the next tick of the brake.
function homeWithBudget(flag, flagWrittenAt, savedAt) {
  const root = home(flag);
  writeFileSync(join(root, 'jht.config.json'), JSON.stringify({ team: { budget: { usd: 3, duration_minutes: 1440, saved_at: savedAt } } }));
  utimesSync(join(root, 'logs', 'daily-halt.flag'), new Date(flagWrittenAt), new Date(flagWrittenAt));
  return root;
}

test('a pause written before the budget now in the config was saved is the old budget\'s: not said (the brake lifts it at its next tick)', () => {
  const old = homeWithBudget(cap({ why: 'period', spent: 0.86 }), '2026-11-16T07:00:00Z', '2026-11-16T09:30:00.000Z');
  assert.equal(budgetPause({ home: old }), null);
  assert.equal(budgetPauseText({ home: old, now: NOW }), null);
});

test('a pause written after the budget was saved is the new budget\'s and is said; no saved_at, no budget, no config: said as before', () => {
  const ofTheNew = { ends_at: '2026-11-17T08:00:00+01:00' }; // the period of the budget saved at 09:30Z ends after it
  assert.equal(budgetPause({ home: homeWithBudget(cap({ why: 'budget', ...ofTheNew }), '2026-11-16T10:00:00Z', '2026-11-16T09:30:00.000Z') })?.why, 'budget');
  assert.equal(budgetPause({ home: homeWithBudget(cap({ why: 'budget' }), '2026-11-16T07:00:00Z', 'not a date') })?.why, 'budget');
  assert.equal(budgetPause({ home: home(cap({ why: 'period' })) })?.why, 'period');
});

test('a flag REWRITTEN after the new budget was saved still names the old period: not said (starts_at / ends_at before saved_at)', () => {
  const rewritten = homeWithBudget(cap({ why: 'period', spent: 0.86, ends_at: '2026-11-16T20:21:00+01:00' }), '2026-11-17T12:30:00Z', '2026-11-17T11:10:00.000Z');
  assert.equal(budgetPause({ home: rewritten }), null);
  const started = homeWithBudget(cap({ why: 'pace', spent: 2, ceiling: 1, starts_at: '2026-11-16T09:00:00+01:00', ends_at: '2026-11-18T09:00:00+01:00' }), '2026-11-17T12:30:00Z', '2026-11-17T11:10:00.000Z');
  assert.equal(budgetPause({ home: started }), null, 'a period that started before the save is the old one');
  // the period of the new budget starts after the save: said
  const fresh = homeWithBudget(cap({ why: 'budget', starts_at: '2026-11-17T12:14:09+01:00', ends_at: '2026-11-18T12:14:09+01:00' }), '2026-11-17T12:30:00Z', '2026-11-17T11:10:00.000Z');
  assert.equal(budgetPause({ home: fresh })?.why, 'budget');
});

test('the RAM guard: the last retirement is said in the status for a day, from the file the guard writes', async () => {
  const { ramGuardText } = awaitedModule;
  const root = home();
  mkdirSync(join(root, 'state'));
  const at = Math.floor(NOW.getTime() / 1000) - 600;
  const write = (body) => writeFileSync(join(root, 'state', 'ram-guard.json'), typeof body === 'string' ? body : JSON.stringify(body));
  write({ at, retired: ['SCOUT-6', 'SCOUT-4'], avail_gib: 0.44, total_gib: 3.7 });
  const text = show(ramGuardText({ home: root, now: NOW }));
  assert.match(text, /2 workers were stopped/);
  assert.match(text, /0\.44 GiB free of 3\.7/);
  assert.equal(ramGuardText({ home: root, now: new Date(NOW.getTime() + 25 * 3600 * 1000) }), null, 'a day later it is no news');
  write('not json');
  assert.equal(ramGuardText({ home: root, now: NOW }), null);
  write({ at, retired: [], avail_gib: 0.4, total_gib: 3.7 });
  assert.equal(ramGuardText({ home: root, now: NOW }), null);
  assert.equal(ramGuardText({ home: home(), now: NOW }), null, 'no file, nothing to say');
});

test('the quota of the subscription: said in the status while the pause stands, with the hour when it is known', async () => {
  const { quotaWallText } = awaitedModule;
  const root = home();
  mkdirSync(join(root, 'state'));
  const write = (file, body) => writeFileSync(join(root, file), JSON.stringify(body));
  const until = new Date(NOW.getTime() + 3600 * 1000).toISOString();
  write('.team-standby.flag', { until, requested_by: 'quota' });
  write('state/quota-wall.json', { on: true, resumes_at: new Date(NOW.getTime() + 1800 * 1000).toISOString(), probe: false });
  assert.match(show(quotaWallText({ home: root, now: NOW })), /quota of your subscription is finished.*restarts by itself at \d\d:\d\d/);
  write('state/quota-wall.json', { on: true, resumes_at: null, probe: true });
  assert.match(show(quotaWallText({ home: root, now: NOW })), /not known when it comes back.*every 30 minutes/);
  write('state/quota-wall.json', { on: false });
  assert.equal(quotaWallText({ home: root, now: NOW }), null, 'a pause that ended says nothing');
  write('state/quota-wall.json', { on: true, resumes_at: null });
  write('.team-standby.flag', { until, requested_by: 'user' });
  assert.equal(quotaWallText({ home: root, now: NOW }), null, 'another pause is not the quota');
  write('.team-standby.flag', { until: new Date(NOW.getTime() - 1000).toISOString(), requested_by: 'quota' });
  assert.equal(quotaWallText({ home: root, now: NOW }), null, 'an expired flag says nothing');
  assert.equal(quotaWallText({ home: home(), now: NOW }), null);
});

test('a pause of a budget the config no longer has is not said: the setup chose a ceiling per day, or jht budget clear (JHT-T345b)', () => {
  const root = home(cap({ why: 'period', spent: 3.1 }));
  writeFileSync(join(root, 'jht.config.json'), JSON.stringify({ version: 1, no_quota_cap: { usd: 10 } }));
  assert.equal(budgetPause({ home: root }), null);
  // the stop the Capitano committed to is no budget of the person: it is still said
  const stop = home(cap({ why: 'stop_at', spent: 2.4, ceiling: 2.4 }));
  writeFileSync(join(stop, 'jht.config.json'), JSON.stringify({ version: 1 }));
  assert.equal(budgetPause({ home: stop }).why, 'stop_at');
  // a config that cannot be read changes nothing: the pause is said
  const broken = home(cap({ why: 'budget' }));
  writeFileSync(join(broken, 'jht.config.json'), '{ not json');
  assert.equal(budgetPause({ home: broken }).why, 'budget');
});

test('the pause of the pace of the ceiling a day is said, though the config has no budget of a period (JHT-T345b)', () => {
  const root = home(cap({ why: 'pace', spent: 8, ceiling: 7.5, budget_usd: 10, resumes_at: '2026-11-15T23:10:00+01:00' }));
  writeFileSync(join(root, 'jht.config.json'), JSON.stringify({ version: 1, no_quota_cap: { usd: 10, pace: true } }));
  assert.equal(budgetPause({ home: root }).why, 'pace');
});

test('a stop of the brake that could not read its limits is said as such, whatever the config holds (JHT-T345b)', () => {
  const root = home(cap({ why: 'brake_error' }));
  writeFileSync(join(root, 'jht.config.json'), JSON.stringify({ version: 1 }));
  assert.match(show(awaitedModule.budgetPauseText({ home: root }), 'en'), /could not read its limits/);
});

test('every reason of the brake is a paused team in the status: the ceiling a day, the tokens of the hour, the credit (JHT-T383)', () => {
  const day = { version: 1, no_quota_cap: { usd: 10, pace: true, tokens_per_hour: 900 } };
  for (const [flag, expected] of [
    [{ why: 'eur', spent: 10.2, ceiling: 10 }, /it spent \$10\.20 today, the ceiling per day you set \(\$10\.00\)\. It goes on tomorrow.*jht budget set --daily-usd/],
    [{ why: 'tokens', spent: 1200, ceiling: 900 }, /it used 1200 tokens in the last hour, the hourly limit you set \(900\)/],
    [{ why: 'credit', spent: 0, ceiling: 0 }, /the credit of your account with the AI provider is gone/],
  ]) {
    const root = home(cap(flag));
    writeFileSync(join(root, 'jht.config.json'), JSON.stringify(day));
    assert.match(show(awaitedModule.budgetPauseText({ home: root }), 'en'), expected);
    assert.equal(budgetPause({ home: root }).why, flag.why);
    for (const language of ['it', 'de', 'es', 'fr', 'hu', 'pt']) assert.doesNotMatch(show(awaitedModule.budgetPauseText({ home: root }), language), /\{|undefined/);
  }
  const removed = home(cap({ why: 'eur', spent: 10.2, ceiling: 10 }));
  writeFileSync(join(removed, 'jht.config.json'), JSON.stringify({ version: 1 }));
  assert.equal(budgetPause({ home: removed }), null, 'the ceiling was taken away: the brake lifts it at its next look');
});

test('the brake knows no reason the status does not', () => {
  const brake = readFileSync(new URL('../../shared/skills/pi_spend_cap.py', import.meta.url), 'utf8');
  const reasons = new Set([...brake.matchAll(/why(?:"|'|)\s*[:=]\s*"([a-z_]+)"/g)].map((m) => m[1]));
  for (const why of ['budget', 'period', 'pace', 'stop_at', 'brake_error', 'eur', 'tokens', 'credit']) assert.ok(reasons.has(why), why);
  for (const why of reasons) {
    const root = home(cap({ why }));
    writeFileSync(join(root, 'jht.config.json'), JSON.stringify({ version: 1, no_quota_cap: { usd: 1, tokens_per_hour: 1, pace: true }, team: { budget: { usd: 1 } } }));
    assert.ok(budgetPause({ home: root }), why);
  }
});
