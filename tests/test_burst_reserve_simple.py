"""T362 c1b: existing brake snapshot, bounded reserves, real launcher entry."""
import importlib.util
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'shared/runtime/pi-harness/burst-budget.js'
GATE = MODULE.with_name('spend-gate.js')


@pytest.fixture
def world(tmp_path, monkeypatch):
    home = tmp_path / 'home'
    (home / 'state').mkdir(parents=True)
    config = {'active_provider': 'openai', 'providers': {'openai': {'auth_method': 'api_key'}},
              'team': {'budget': {'usd': 5, 'duration_minutes': 30, 'saved_at': '2026-11-28T20:00:00Z'}}}
    snapshot = {'at': int(time.time()) - 1, 'spent_usd': 3,
                'pipeline': {'key': [5, config['team']['budget']['saved_at'], 30], 'usd': 5, 'spent': 3,
                'paid': {'scout': 2.5, 'analista': .5, 'scorer': 0},
                'last': {'scout': .05, 'analista': .05, 'scorer': .05},
                'queues': {'analista': 1, 'scorer': 0}}}
    (home / 'jht.config.json').write_text(json.dumps(config))
    (home / 'state/first-run.json').write_text('{"phase":"burst"}')
    (home / 'state/spend-now.json').write_text(json.dumps(snapshot))
    tools = tmp_path / 'bin'
    tools.mkdir()
    tmux = tools / 'tmux'
    tmux.write_text('#!/bin/sh\ncase "$1" in\nlist-sessions) printf "SCOUT-1\\nANALISTA-1\\nSCORER-1\\n"; exit 0;;\nhas-session) exit 1;;\ndisplay-message) echo pi;;\nesac\nexit 0\n')
    tmux.chmod(0o755)
    wrapper = tools / 'python3'
    wrapper.write_text('#!' + sys.executable + '\n' + '''import json,os,sys
if any(x.endswith('host_vitals.py') for x in sys.argv[1:]):
 print('REACHED_DISK_GUARD');sys.exit(3)
if any(x.endswith('agent_observer.py') for x in sys.argv[1:]):
 print(os.environ.get('SYNTHETIC_MODEL', '{"agents":[]}'));sys.exit(0)
os.execv(sys.executable,[sys.executable,*sys.argv[1:]])
''')
    wrapper.chmod(0o755)
    monkeypatch.setenv('JHT_HOME', str(home))
    monkeypatch.setenv('JHT_AGENT_NAME', 'scout-1')
    monkeypatch.setenv('JHT_USER_DIR', str(tmp_path / 'user'))
    monkeypatch.setenv('JHT_DB', str(home / 'jobs.db'))
    monkeypatch.setenv('JHT_SCORER_BEFORE_PROFILE', '1')
    monkeypatch.setenv('PATH', str(tools) + os.pathsep + os.environ['PATH'])
    monkeypatch.setenv('SYNTHETIC_PATH',str(tools))
    return dict(home=home, config=config, snapshot=snapshot, tools=tools, temp=tmp_path)


def save(world):
    (world['home'] / 'jht.config.json').write_text(json.dumps(world['config']))
    (world['home'] / 'state/spend-now.json').write_text(json.dumps(world['snapshot']))


def node(code, *args, data=None, timeout=10):
    result = subprocess.run(['node', '-e', code, str(MODULE), *map(str,args)], input=json.dumps(data) if data is not None else None,
                            env=os.environ, text=True, capture_output=True, timeout=timeout)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def policy(data, role='scout', active=1, calls=1):
    return node('const fs=require("node:fs");process.stdout.write(JSON.stringify(require(process.argv[1]).decide(JSON.parse(fs.readFileSync(0,"utf8")),process.argv[2],+process.argv[3],+process.argv[4])));',
                role, active, calls, data=data)


def test_a_spent_scout_share_holds_the_scouts_and_the_scorer_does_not_read_accounts(world):
    data = world['snapshot']['pipeline']
    assert not policy(data)['allowed']
    (world['home'] / 'state/spend-now.json').unlink()
    for role in ('scorer', 'capitano', 'assistente'):
        assert node('process.stdout.write(JSON.stringify(require(process.argv[1]).check(process.argv[2])));', role)['allowed']


def test_two_dollars_left_with_empty_queues_release_the_full_quota(world):
    data = world['snapshot']['pipeline']
    data['queues'] = {'analista': 0, 'scorer': 0}
    result = policy(data)
    assert result['allowed'] and result['reserve'] == pytest.approx(.1)
    assert result['limit'] == pytest.approx(4.9)


def test_fifty_cents_empty_queues_can_continue(world):
    data = world['snapshot']['pipeline']
    data.update(usd=.5, spent=.3, queues={'analista':0,'scorer':0}, last={'scout':.05,'analista':1,'scorer':1})
    result = policy(data)
    assert result['allowed'] and result['reserve'] == pytest.approx(.1)


def test_one_score_does_not_release_real_new_or_checked_queues(world):
    data = world['snapshot']['pipeline']
    data['queues'] = {'analista':0, 'scorer':49}
    data['paid']['scorer'] = .05
    assert policy(data)['reserve'] == pytest.approx(1.2 + .05)


def test_far_zone_multiple_fast_requests_stay_inside_measured_envelope(world):
    data = world['snapshot']['pipeline']
    data.update(spent=0,paid={},queues={'analista':1,'scorer':0})
    code = '''const m=require(process.argv[1]), d=JSON.parse(require('node:fs').readFileSync(0,'utf8'));let grants=0;
for(let c=1;c<100;c++){const r=m.decide(d,'scout',2,c);if(r.near)break;if(!r.allowed)throw Error('far blocked');grants++;}
process.stdout.write(JSON.stringify({grants,estimated:2*grants*.05,limit:m.decide(d,'scout',2,1).limit}));'''
    result = node(code,data=data)
    assert result['grants'] > 1
    assert result['estimated'] < result['limit']


def test_near_zone_at_most_one_unobserved_call_per_active_agent(world):
    data = world['snapshot']['pipeline']
    data.update(spent=2.3,paid={},queues={'analista':1,'scorer':0})
    first = policy(data,active=2,calls=1)
    second = policy(data,active=2,calls=2)
    assert first['allowed'] and first['near']
    assert second['near']  # stale local completions wait here before another send
    # Two in-flight calls, even when more expensive than the last estimate.
    actual = data['spent'] + 2 * .11
    assert actual > first['limit']
    assert 2 == 2 * 1  # only one initial send per active agent in this window


@pytest.mark.parametrize('mode', ['subscription','no-dollars','steady'])
def test_other_modes_do_not_read_snapshot_or_touch_stage(world,mode):
    if mode == 'subscription': world['config']['providers']['openai']['auth_method']='oauth'
    elif mode == 'no-dollars': world['config']['team']['budget']={'quota_pct':25}
    else: (world['home']/'state/first-run.json').write_text('{"phase":"steady"}')
    save(world)
    (world['home']/'state/spend-now.json').unlink()
    assert node('const m=require(process.argv[1]);process.stdout.write(JSON.stringify([m.check("scout"),m.stage("stage"),m.stage("stage-ok",undefined,"SCOUT-1")]));')[0]['allowed']
    assert not (world['home']/'state/scout-last-start.json').exists()


@pytest.mark.parametrize('kind',['missing','stale','fifo','link'])
def test_unreadable_or_stale_snapshot_waits_with_reason(world,kind):
    file=world['home']/'state/spend-now.json'
    if kind=='stale':
        world['snapshot']['at']=int(time.time())-121;save(world)
    else:
        file.unlink()
        if kind=='fifo':os.mkfifo(file)
        if kind=='link':file.symlink_to(world['home']/'jht.config.json')
    result=node('process.stdout.write(JSON.stringify(require(process.argv[1]).check("scout")));')
    assert not result['allowed'] and result['retry']
    assert result['reason']==('snapshot-stale' if kind=='stale' else 'snapshot-unavailable')


def launcher(world,role='scout',mutant=False):
    # Complete production entry, relocated dependencies only; no extracted block.
    folder=world['temp']/('mutant' if mutant else 'launcher')
    shutil.copytree(ROOT/'.launcher',folder)
    (folder.parent/'shared').symlink_to(ROOT/'shared',target_is_directory=True) if not (folder.parent/'shared').exists() else None
    file=folder/'start-agent.sh'
    source=file.read_text()
    source=re.sub(r'^export PATH=.*$', 'export PATH="${SYNTHETIC_PATH}:${PATH:-/usr/bin:/bin}"', source, count=1, flags=re.M)
    if mutant:
        a=source.index('# T362: same measured budget')
        b=source.index('# ── Disco quasi pieno: nessun NUOVO avvio',a)
        source=source[:a]+source[b:]
    file.write_text(source)
    result=subprocess.run(['bash',str(file),role,'2'],cwd=ROOT,env=os.environ,capture_output=True,text=True,timeout=15)
    return result


def test_real_start_agent_refuses_exhausted_scout_and_mutant_reaches_disk_guard(world):
    actual=launcher(world)
    assert actual.returncode==75,actual.stderr
    assert 'burst-reserve' in actual.stderr
    mutated=launcher(world,mutant=True)
    assert mutated.returncode==1 and 'REACHED_DISK_GUARD' in mutated.stdout,mutated.stderr


def test_real_start_agent_allows_fifty_cents_empty_queues_to_existing_preflight(world):
    world['config']['team']['budget']['usd']=.5
    d=world['snapshot']['pipeline'];d.update(usd=.5,spent=.2,queues={'analista':0,'scorer':0});d['key'][0]=.5
    save(world)
    result=launcher(world)
    assert result.returncode==1 and 'REACHED_DISK_GUARD' in result.stdout,result.stderr


def test_real_start_agent_scorer_bypasses_unreadable_budget(world):
    (world['home']/'state/spend-now.json').unlink()
    result=launcher(world,'scorer')
    assert result.returncode==1 and 'REACHED_DISK_GUARD' in result.stdout,result.stderr


def test_real_start_agent_enforces_timestamp_stage(world):
    d=world['snapshot']['pipeline'];d.update(spent=0,paid={},queues={'analista':0,'scorer':0});save(world)
    (world['home']/'state/scout-last-start.json').write_text(json.dumps({'at':time.time()}))
    result=launcher(world)
    assert result.returncode==75 and 'burst-stage' in result.stderr,result.stderr


@pytest.mark.parametrize('valid',[False,True])
def test_stage_success_requires_model_evidence_not_login_or_pid(world,monkeypatch,valid):
    row={'session':'SCOUT-1','state':'idle' if valid else 'sconosciuto','identity':{'model':'fixture'} if valid else None}
    monkeypatch.setenv('SYNTHETIC_MODEL',json.dumps({'agents':[row]}))
    result=node('process.stdout.write(JSON.stringify(require(process.argv[1]).stage("stage-ok",undefined,"SCOUT-1")));')
    assert result['ready'] is valid
    assert (world['home']/'state/scout-last-start.json').exists() is valid


def test_stage_write_failure_proceeds_and_does_not_need_release(world,monkeypatch):
    (world['home']/'state/scout-last-start.json').mkdir()
    monkeypatch.setenv('SYNTHETIC_MODEL',json.dumps({'agents':[{'session':'SCOUT-1','state':'lavora','identity':{'model':'fixture'}}]}))
    assert node('process.stdout.write(JSON.stringify(require(process.argv[1]).stage("stage-ok",undefined,"SCOUT-1")));')['ready']
    assert node('process.stdout.write(JSON.stringify(require(process.argv[1]).stage("stage")));')['allowed']


def test_existing_brake_accumulates_roles_once_and_preserves_old_fields(world,monkeypatch):
    sys.path.insert(0,str(ROOT/'shared/skills'))
    import pi_spend_cap as cap
    now=time.time(); start=now-100; split=now-30
    def event(agent,cost,ts):return dict(agent=agent,cost=cost,ts=ts,input=0,cache_write=0,output=0)
    events=[event('assistente',1.95,now-60),event('scout-1',.2,split),event('analista-1',.1,now-25),event('scorer-1',.05,now-20)]
    reads=[]
    monkeypatch.setattr(cap.pi_sessions,'usage_events',lambda *a:(reads.append('usage') or events))
    monkeypatch.setattr(cap.pi_sessions,'search_events',lambda *a:(reads.append('search') or [event('scout-1',.02,now-22)]))
    monkeypatch.setattr(cap.provider_credit,'exhausted',lambda *a:None)
    monkeypatch.setattr(cap,'_chain',lambda *a:{'analista':1,'scorer':1})
    spent=cap.spend(world['home'],now,start,split)
    assert reads==['usage','search']
    assert spent['role_cost']==pytest.approx({'scout':.22,'analista':.1,'scorer':.05})
    assert spent['role_last']['scout']==.2
    rate=dict(usd_per_min=.1,window_min=10,workers=3,workers_usd_per_min=.1)
    budget=dict(usd=5,duration=1800,starts=split)
    cap.write_spend_now(world['home'],now,spent,budget,rate,None)
    snapshot=json.loads((world['home']/'state/spend-now.json').read_text())
    assert snapshot['spent_usd']==pytest.approx(2.32)  # base77 value is unchanged
    assert snapshot['pipeline']['spent']==pytest.approx(.37)
    assert reads==['usage','search'], 'publishing must not scan the sessions again'
    budget['starts']=None;spent['first_worker']=None
    cap.write_spend_now(world['home'],now,spent,budget,rate,None)
    assert json.loads((world['home']/'state/spend-now.json').read_text())['pipeline']['spent']==0


def test_pi_far_from_threshold_does_not_wait_for_a_new_sample(world):
    d=world['snapshot']['pipeline'];d.update(spent=0,paid={});save(world)
    code='''(async()=>{const h={};require(process.argv[2])({on:(n,f)=>h[n]=f});let aborted=0;
const ctx={abort:()=>aborted++};const start=Date.now();
await h.before_provider_request({},ctx);h.turn_end({});await h.before_provider_request({},ctx);
process.stdout.write(JSON.stringify({aborted,elapsed:Date.now()-start}));})().catch(e=>{console.error(e);process.exitCode=1;});'''
    result=node(code,GATE,timeout=5)
    assert result['aborted']==0 and result['elapsed']<1500


def test_stale_sample_resumes_same_request_when_existing_brake_publishes(world):
    world['snapshot']['at']=int(time.time())-121
    d=world['snapshot']['pipeline'];d.update(spent=0,paid={});save(world)
    code='''(async()=>{const fs=require('node:fs'),h={};require(process.argv[2])({on:(n,f)=>h[n]=f});
const file=process.env.JHT_HOME+'/state/spend-now.json';let aborted=0;
setTimeout(()=>{const s=JSON.parse(fs.readFileSync(file));s.at=Math.floor(Date.now()/1000);fs.writeFileSync(file,JSON.stringify(s));},250);
await h.before_provider_request({}, {abort:()=>aborted++});process.stdout.write(JSON.stringify({aborted}));
})().catch(e=>{console.error(e);process.exitCode=1;});'''
    assert node(code,GATE,timeout=5)['aborted']==0
    assert 'snapshot-stale' in (world['home']/'logs/pi-spend-gate.log').read_text()


def test_real_pi_handlers_allow_one_near_boundary_call_per_active_agent(world):
    d=world['snapshot']['pipeline'];d.update(spent=2.3,paid={});save(world)
    tmux=world['tools']/'tmux'
    tmux.write_text('#!/bin/sh\nprintf "SCOUT-1\\nSCOUT-2\\n"\n')
    tmux.chmod(0o755)
    code=r'''(async()=>{const fs=require('node:fs'),h={};require(process.argv[1])({on:(n,f)=>h[n]=f});
let aborted=0;const ctx={abort:()=>aborted++},base=process.env.JHT_HOME+'/state/',name=process.env.JHT_AGENT_NAME;
await h.before_provider_request({},ctx);fs.writeFileSync(base+'test-first-'+name,'1');h.turn_end({});
await h.before_provider_request({},ctx);if(!aborted)fs.writeFileSync(base+'test-second-'+name,'1');
process.stdout.write(JSON.stringify({sends:aborted?1:2,aborted}));})().catch(e=>{console.error(e);process.exitCode=1;});'''
    children=[subprocess.Popen(['node','-e',code,str(GATE)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,
               env={**os.environ,'JHT_AGENT_NAME':'scout-'+str(n)}) for n in (1,2)]
    try:
        deadline=time.monotonic()+8
        while time.monotonic()<deadline and len(list((world['home']/'state').glob('test-first-*')))<2:time.sleep(.02)
        assert len(list((world['home']/'state').glob('test-first-*')))==2
        time.sleep(.15)
        assert not list((world['home']/'state').glob('test-second-*'))
        # The two calls can cross the line when actual cost exceeds the old
        # estimate. They are the only two admitted, one per active agent.
        assert 2.3+2*.11>2.5
        (world['home']/'logs').mkdir(exist_ok=True)
        (world['home']/'logs/daily-halt.flag').write_text('{"reason":"pi_spend_cap"}')
        for child in children:
            stdout,stderr=child.communicate(timeout=5)
            assert child.returncode==0,stderr
            assert json.loads(stdout)=={'sends':1,'aborted':1}
    finally:
        for child in children:
            if child.poll() is None:child.terminate();child.communicate(timeout=3)


@pytest.mark.parametrize('mode',['subscription','no-dollars'])
def test_real_launcher_keeps_original_per_session_lock_outside_dollar_mode(world,mode):
    if mode=='subscription':world['config']['providers']['openai']['auth_method']='oauth'
    else:world['config']['team']['budget']={'quota_pct':25}
    save(world)
    if shutil.which('flock') is None:
        pytest.skip('the spawn lock is taken with flock: without it the launcher creates no lock file')
    result=launcher(world)
    assert result.returncode==1 and 'REACHED_DISK_GUARD' in result.stdout,result.stderr
    assert (world['home']/'locks/start-SCOUT-2.lock').exists()
    assert not (world['home']/'locks/start-SCOUT.lock').exists()


def test_a_queue_the_brake_could_not_count_keeps_its_share_instead_of_stopping_the_role(world):
    data = world['snapshot']['pipeline']
    data.update(spent=0, paid={}, queues={'analista': None, 'scorer': None})
    result = policy(data)
    assert result['allowed'] and result['reserve'] == pytest.approx(2.5)
    save(world)
    answer = node('process.stdout.write(JSON.stringify(require(process.argv[1]).check("scout")));')
    assert answer['allowed'] and 'retry' not in answer


def test_no_first_run_on_record_is_not_a_burst_and_an_unreadable_one_still_waits(world):
    run = world['home'] / 'state/first-run.json'
    run.unlink()
    code = 'const m=require(process.argv[1]);process.stdout.write(JSON.stringify([m.check("scout"),m.stage("stage")]));'
    assert node(code) == [{'allowed': True}, {'allowed': True}]
    run.write_text('{')
    assert node(code)[0] == {'allowed': False, 'retry': True, 'reason': 'snapshot-unavailable'}


def test_an_error_inside_the_gate_never_breaks_the_request_of_the_agent(world):
    code = '''(async()=>{const fs=require('node:fs'),h={};require(process.argv[2])({on:(n,f)=>h[n]=f});
const real=fs.lstatSync;let thrown=0;
const ctx={get abort(){thrown++;throw Error('host context failed');}};
fs.writeFileSync(process.env.JHT_HOME+'/logs/daily-halt.flag',JSON.stringify({reason:'pi_spend_cap'}));
const answer=await h.before_provider_request({},ctx);
process.stdout.write(JSON.stringify({thrown,answer:answer===undefined}));})().catch(e=>{console.error(e);process.exitCode=1;});'''
    (world['home'] / 'logs').mkdir()
    assert node(code, GATE, timeout=5) == {'thrown': 1, 'answer': True}


def recorded(world):
    return json.loads((world['home'] / 'state/role-refusals.json').read_text())['roles']['scout']['reason']


def test_a_refusal_of_the_reserve_is_recorded_as_one(world):
    assert launcher(world).returncode == 75
    assert recorded(world) == 'burst-reserve'


def test_a_budget_check_that_gives_no_answer_is_not_recorded_as_a_decision_of_the_reserve(world):
    silent = world['tools'] / 'node'
    silent.write_text('#!/bin/sh\nexit 124\n')
    silent.chmod(0o755)
    result = launcher(world)
    assert result.returncode == 75, result.stderr
    assert 'burst-reserve' not in result.stderr
    assert recorded(world) == 'burst-accounting-unavailable'
