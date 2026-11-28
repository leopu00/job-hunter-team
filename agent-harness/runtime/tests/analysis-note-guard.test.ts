import { mkdtempSync, readFileSync, rmSync, writeFileSync, mkdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { beforeEach, afterEach, it, expect } from 'vitest';
import { openJobsDb, type Database } from '../src/db/jobs-db.ts';
import { updatePosition, analysisSentenceCount } from '../src/db/db-update.ts';
import type { Parsed } from '../src/db/argv.ts';
import { dbQuery } from '../src/db/db-query.ts';
import { noteHeldIds, noteStatePath } from '../../../shared/analysis-note-state.js';
import { loadRolePrompt } from '../src/parity/role-prompt.ts';

const cases = JSON.parse(readFileSync(new URL('../../../tests/fixtures/analysis-notes.json', import.meta.url),'utf8')) as Record<string,{short:string;valid:string}>;
let root: string, db: Database, originalHome: string | undefined;
beforeEach(() => {
 root=mkdtempSync(join(tmpdir(),'jht-note-')); originalHome=process.env['JHT_HOME'];process.env['JHT_HOME']=root;
 db=openJobsDb(join(root,'jobs.db'));
 for(const id of [1,2]) db.prepare('INSERT INTO positions(id,title,company,url,status) VALUES(?,?,?,?,?)').run(id,'Synthetic role','Example',`https://jobs.example/${id}`,'new');
});
afterEach(() => {db.close();if(originalHome===undefined) delete process.env['JHT_HOME']; else process.env['JHT_HOME']=originalHome; rmSync(root,{recursive:true,force:true});});

// updatePosition receives parsed argv: absent switches are null, not undefined.
const parsed = (fields: Parsed): Parsed => new Proxy(fields, {
  get: (target, key) => typeof key === 'string' ? target[key] ?? null : undefined,
});

for(const [lang,note] of Object.entries(cases)) it(`${lang}: two refusals followed by a valid third write`,()=>{
 for(const attempt of [1,2]) {
  const result=updatePosition(db,parsed({id:1,notes:note.short,title:'Changed'}),'analista-1','local');
  expect(result.exitCode).toBe(1);expect(result.stderr).toContain(`Attempt ${attempt}/3`);
  expect(db.prepare('SELECT notes,title FROM positions WHERE id=1').get()).toEqual({notes:null,title:'Synthetic role'});
 }
 expect(updatePosition(db,parsed({id:1,notes:note.valid,status:'excluded'}),'analista-1','local').exitCode).toBe(0);
 expect(noteHeldIds(root)).toEqual([]);
 expect(analysisSentenceCount(note.valid)).toBeGreaterThanOrEqual(2);
});
it('holds after the third refusal, next queue skips it, one Captain notice and manual correction releases it',()=>{
 for(let i=0;i<4;i++) expect(updatePosition(db,parsed({id:1,notes:cases['en']!.short}),'analista-1','local').exitCode).toBe(1);
 expect(noteHeldIds(root)).toEqual([1]);
 expect(db.prepare("SELECT COUNT(*) AS n FROM pending_user_messages WHERE agent='capitano'").get()).toEqual({n:1});
 const query=dbQuery(()=>db,['next-for-analista','--json'],{allowed:['next-for-analista'],refuse:()=>({stdout:'',exitCode:1})});
 expect(query.exitCode).toBe(0);expect(query.stdout).not.toContain('"id": 1');expect(query.stdout).toContain('"id": 2');
 expect(updatePosition(db,parsed({id:1,notes:'Manual correction.'}),'user','local').exitCode).toBe(0);
 expect(noteHeldIds(root)).toEqual([]);
});
it('missing or unreadable local state does not block the queue',()=>{
 mkdirSync(join(root,'state'));
 writeFileSync(noteStatePath(root),'broken');
 expect(noteHeldIds(root)).toEqual([]);
 expect(updatePosition(db,parsed({id:1,notes:cases['en']!.short}),'analista-1','local').stderr).toContain('Attempt 1/3');
});
it('loads the note contract in seven actual Analyst prompts',async()=>{
 const appRoot=new URL('../../../',import.meta.url).pathname.replace(/\/$/,'');
 for(const locale of ['en','it','de','es','fr','pt','hu'] as const) {
  const prompt=await loadRolePrompt({appRoot,role:'analista',locale});
  expect(prompt.identity).toContain('[ANALYSIS-NOTE-CONTRACT]');
  expect(prompt.identity).toContain('next-for-analista');
  expect(prompt.identity).toContain(cases[locale]!.valid.replaceAll('\n','\\n'));
 }
});
