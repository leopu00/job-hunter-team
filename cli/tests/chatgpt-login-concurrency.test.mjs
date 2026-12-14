import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawn } from 'node:child_process';
import { setTimeout as sleep } from 'node:timers/promises';

for (const kind of ['valid-owner', 'invalid-owner']) test(`two real reapers of the same expired ${kind} generation cannot both enter login`, { timeout: 20000 }, async () => {
  const home = fs.mkdtempSync(join(tmpdir(), 'jht-reapers-'));
  const lock = join(home, 'state/chatgpt-login.lock');
  fs.mkdirSync(lock, { recursive: true });
  fs.writeFileSync(join(lock, 'owner.json'), kind === 'valid-owner' ? JSON.stringify({ token: 'expired', pid: process.pid, expires: Date.now() - 1000 }) : '{broken');
  if (kind === 'invalid-owner') {
    const old = new Date(Date.now() - 16 * 60 * 1000);
    fs.utimesSync(lock, old, old);
  }
  const driver = join(home, 'reaper.mjs');
  const moduleUrl = new URL('../src/auth/chatgpt-login.js', import.meta.url).href;
  fs.writeFileSync(driver, `
import fs from 'node:fs';
import { join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { loginChatGpt } from ${JSON.stringify(moduleUrl)};
const home=process.env.JHT_HOME, id=process.env.REAPER_ID;
const read=fs.readFileSync, rm=fs.rmSync;
const kind=process.env.REAPER_KIND;
let held=false;
function barrier() {
 held=true; fs.writeFileSync(join(home,'ready-'+id),'');
 while (!fs.existsSync(join(home,'go-'+id))) Atomics.wait(new Int32Array(new SharedArrayBuffer(4)),0,0,10);
}
fs.readFileSync=function(path,...args) {
  const value=read.call(this,path,...args);
  if (kind==='valid-owner' && !held && String(path).startsWith(join(home,'state/chatgpt-login.lock','owner')) && JSON.parse(value).expires < Date.now()) {
    barrier();
  }
  return value;
};
fs.rmSync=function(path,...args) {
 if (kind==='invalid-owner' && !held && String(path)===join(home,'state/chatgpt-login.lock','owner.json')) barrier();
 return rm.call(this,path,...args);
};
const result=await loginChatGpt({method:'browser',input:{isTTY:false},check:async()=>({result:'ok'}),output(){},load:async()=>({
  oauth:{async login({signal}){
    fs.writeFileSync(join(home,'entered-'+id),'');
    while(!fs.existsSync(join(home,'finish-'+id))) { signal.throwIfAborted(); await sleep(10); }
    return { type: 'oauth', clientId: 'issued', scopes: ['chatgpt.tokens.use.direct'] };
  }},store:{async modify(){}}
})});
process.exitCode=result.status;
`);
  const children = ['a', 'b'].map((id) => {
    const child = spawn(process.execPath, [driver], { env: { ...process.env, JHT_HOME: home, REAPER_ID: id, REAPER_KIND: kind }, stdio: 'ignore' });
    const done = new Promise((resolve, reject) => { child.once('error', reject); child.once('exit', (code) => resolve(code)); });
    return { id, child, done };
  });
  const waitFor = async (predicate) => {
    const deadline = Date.now() + 7000;
    while (!predicate() && Date.now() < deadline) await sleep(10);
    assert.ok(predicate(), 'concurrent recovery did not reach the expected barrier');
  };
  try {
    await waitFor(() => children.every(({ id }) => fs.existsSync(join(home, `ready-${id}`))));
    fs.writeFileSync(join(home, 'go-a'), '');
    await waitFor(() => fs.existsSync(join(home, 'entered-a')));
    fs.writeFileSync(join(home, 'go-b'), '');
    await waitFor(() => children[1].child.exitCode !== null || fs.existsSync(join(home, 'entered-b')));
    assert.equal(fs.existsSync(join(home, 'entered-b')), false, 'a stale snapshot removed the new owner and admitted a second login');
    assert.equal(await children[1].done, 1);
    fs.writeFileSync(join(home, 'finish-a'), '');
    assert.equal(await children[0].done, 0);
  } finally {
    for (const { id } of children) for (const prefix of ['go-', 'finish-']) fs.writeFileSync(join(home, prefix + id), '');
    await Promise.all(children.map(({ done }) => done));
    fs.rmSync(home, { recursive: true });
  }
});
