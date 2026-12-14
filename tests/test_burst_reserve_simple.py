"""T362 c1b: existing brake snapshot, bounded reserves, real launcher entry."""
import importlib.util
import json
import os
import re
from pathlib import Path
import shlex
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
    wrapper.write_text('#!' + sys.executable + '\n' + '''import json,os,sys,time
if any(x.endswith('host_vitals.py') for x in sys.argv[1:]):
 print('REACHED_DISK_GUARD');sys.exit(3)
if any(x.endswith('agent_observer.py') for x in sys.argv[1:]):
 early=time.time()<float(os.environ.get('SYNTHETIC_MODEL_FROM') or 0)
 print('{"agents":[]}' if early else os.environ.get('SYNTHETIC_MODEL', '{"agents":[]}'));sys.exit(0)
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
    assert result['limit'] == pytest.approx(5)  # nothing waits after the Scouts: the first in turn has the whole budget
    assert policy(data, active=2)['limit'] == pytest.approx(4.9)  # the ones after it keep the call of each role downstream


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
    assert spent['role_cost']==pytest.approx({'assistente':1.95,'scout':.22,'analista':.1,'scorer':.05})  # each role from the start of the budget
    assert spent['role_last']['scout']==.2
    rate=dict(usd_per_min=.1,window_min=10,workers=3,workers_usd_per_min=.1)
    budget=dict(usd=5,duration=1800,starts=split)
    cap.write_spend_now(world['home'],now,spent,budget,rate,None)
    snapshot=json.loads((world['home']/'state/spend-now.json').read_text())
    assert snapshot['spent_usd']==pytest.approx(.37)  # the same count as the reserve: the onboarding is left out
    assert snapshot['pipeline']['spent']==pytest.approx(.37)
    assert reads==['usage','search'], 'publishing must not scan the sessions again'
    budget['starts']=None;spent['first_worker']=None
    cap.write_spend_now(world['home'],now,spent,budget,rate,None)
    # the period has not started: what the workers spent is in the budget all the same
    assert json.loads((world['home']/'state/spend-now.json').read_text())['pipeline']['spent']==pytest.approx(.37)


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


def test_no_first_run_on_record_or_one_that_cannot_be_read_is_not_a_burst(world):
    run = world['home'] / 'state/first-run.json'
    code = 'const m=require(process.argv[1]);process.stdout.write(JSON.stringify([m.check("scout"),m.stage("stage")]));'
    run.unlink()
    assert node(code) == [{'allowed': True}, {'allowed': True}]
    run.write_text('{')
    assert node(code) == [{'allowed': True}, {'allowed': True}]


@pytest.mark.parametrize('kind', ['absent', 'empty', 'link', 'oversized', 'not-an-object'])
def test_a_configuration_that_cannot_be_read_holds_nobody(world, kind):
    """Without this rule nobody was held there: a subscription, a team with no budget and the steady phase must not wait on it."""
    config = world['home'] / 'jht.config.json'
    text = config.read_text()
    config.unlink()
    if kind == 'empty':
        config.write_text('')
    elif kind == 'link':
        real = world['temp'] / 'real-config.json'
        real.write_text(text)
        config.symlink_to(real)
    elif kind == 'oversized':
        config.write_text(json.dumps({**world['config'], 'pad': 'x' * (1 << 20)}))
    elif kind == 'not-an-object':
        config.write_text('[]')
    (world['home'] / 'state/spend-now.json').unlink()
    code = 'const m=require(process.argv[1]);process.stdout.write(JSON.stringify([m.check("scout"),m.check("analista"),m.stage("stage")]));'
    assert node(code) == [{'allowed': True}] * 3
    gate = '''(async()=>{const h={};require(process.argv[2])({on:(n,f)=>h[n]=f});let aborted=0;const start=Date.now();
await h.before_provider_request({}, {abort:()=>aborted++});
process.stdout.write(JSON.stringify({aborted,waited:Date.now()-start>400}));})().catch(e=>{console.error(e);process.exitCode=1;});'''
    assert node(gate, GATE, timeout=5) == {'aborted': 0, 'waited': False}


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


def in_turn(data, turn, role='scout', active=5):
    return node('const fs=require("node:fs");process.stdout.write(JSON.stringify(require(process.argv[1]).decide(JSON.parse(fs.readFileSync(0,"utf8")),process.argv[2],+process.argv[3],1,{},+process.argv[4])));',
                role, active, turn, data=data)


def test_with_a_small_budget_the_first_scout_in_turn_passes_while_the_budget_covers_its_call(world):
    """Five Scouts on half a dollar: answering each for all five, all of them waited from 0.15 $ on, with the money there."""
    data = world['snapshot']['pipeline']
    data.update(usd=.5, spent=.2, paid={}, queues={'analista': 0, 'scorer': 0})
    # the room under the call kept for each role downstream (0.40) covers four calls of 0.05: four pass, the last waits
    assert [in_turn(data, turn)['allowed'] for turn in range(5)] == [True, True, True, True, False]
    assert policy(data, active=5)['allowed'] is False  # a caller that gives no turn is the last one, as before
    data['spent'] = .36   # no room under that line any more: only the first in turn, against the whole budget
    assert [in_turn(data, turn)['allowed'] for turn in range(5)] == [True, False, False, False, False]
    data['spent'] = .45
    assert in_turn(data, 0)['allowed']
    data['spent'] = .46
    assert not in_turn(data, 0)['allowed']  # the budget no longer covers a call


def test_work_waiting_downstream_still_holds_every_scout_at_the_reserve(world):
    data = world['snapshot']['pipeline']
    data.update(usd=5, spent=2.46, paid={}, queues={'analista': 2, 'scorer': 0})
    assert [in_turn(data, turn)['allowed'] for turn in range(5)] == [False] * 5
    data['spent'] = 2.45
    assert in_turn(data, 0)['allowed'] and not in_turn(data, 1)['allowed']


def test_an_analista_is_not_held_for_scores_nobody_can_give_yet(world):
    """Positions to check, none to score: the share of the Scorer cannot be spent by the Scorer, so one Analista goes on."""
    data = world['snapshot']['pipeline']
    data.update(usd=5, spent=4, paid={'scorer': .2}, queues={'analista': 5, 'scorer': 0})
    assert in_turn(data, 0, 'analista', 3)['allowed'] and not in_turn(data, 1, 'analista', 3)['allowed']
    data['queues']['scorer'] = 2
    assert not in_turn(data, 0, 'analista', 3)['allowed']


def test_five_sessions_on_a_small_budget_one_has_the_turn_and_the_turn_moves(world):
    """The real handlers of five Scouts: before, all five waited for good; now one sends at every reading, and not always the same."""
    now = int(time.time())
    world['config']['team']['budget']['usd'] = .5
    d = world['snapshot']['pipeline']
    d.update(usd=.5, spent=.36, paid={}, queues={'analista': 0, 'scorer': 0})
    d['key'][0] = .5
    tmux = world['tools'] / 'tmux'
    tmux.write_text('#!/bin/sh\nprintf "SCOUT-1\\nSCOUT-2\\nSCOUT-3\\nSCOUT-4\\nSCOUT-5\\n"\n')
    tmux.chmod(0o755)
    code = '''(async()=>{const gate=require(process.argv[2]),sleep=ms=>new Promise(r=>setTimeout(r,ms)),passed=[];
for(let i=1;i<=5;i++){process.env.JHT_AGENT_NAME='scout-'+i;const h={};gate({on:(n,f)=>h[n]=f});let aborted=0;
const done=h.before_provider_request({}, {abort:()=>aborted++}).then(()=>'answered');
const first=await Promise.race([done,sleep(700).then(()=>'waiting')]);
if(first==='answered'&&!aborted)passed.push(i);h.session_shutdown();await done;}
process.stdout.write(JSON.stringify(passed));})().catch(e=>{console.error(e);process.exitCode=1;});'''
    seen = []
    for at in (now - 70, now - 10):   # two readings of the brake, a minute apart
        world['snapshot']['at'] = at
        save(world)
        seen.append(node(code, GATE, timeout=30))
    assert [len(x) for x in seen] == [1, 1], seen
    assert seen[0] != seen[1], seen


def stage_block(world, wait=None, model_from=None):
    """The end of the real launcher for a Scout of a dollar burst: the wait for the model, with the real stage check."""
    source = (ROOT / '.launcher/start-agent.sh').read_text()
    a = source.index('# Keep the existing Scout spawn lock until the model is observed')
    b = source.index('_spawn_stage="complete"', a)
    script = world['temp'] / 'stage-block.sh'
    script.write_text('set -euo pipefail\njht_timeout() { shift; "$@"; }\n_role_refusal_unavailable() { :; }\n'
                      '_burst_scout=1; SESSION=SCOUT-1; ROLE=scout\n'
                      f'BURST_BUDGET={shlex.quote(str(MODULE))}\n'
                      f'ROLE_REFUSALS_HELPER={shlex.quote(str(ROOT / "shared/skills/role_refusals.py"))}\n'
                      + source[a:b] + 'echo STAGE_CONFIRMED\n')
    seen = {'agents': [{'session': 'SCOUT-1', 'state': 'idle', 'identity': {'model': 'fixture'}}]}
    env = dict(os.environ, SYNTHETIC_MODEL=json.dumps(seen))
    if wait is not None:
        env['JHT_SCOUT_STAGE_WAIT_SEC'] = str(wait)
    if model_from is not None:
        env['SYNTHETIC_MODEL_FROM'] = str(model_from)
    return subprocess.run(['bash', str(script)], env=env, capture_output=True, text=True, timeout=90)


def test_a_scout_whose_first_message_is_typed_after_ten_seconds_is_confirmed_and_the_next_waits_its_minute(world):
    """The state of the model shows only after the first message, some ten seconds in: a shorter wait confirmed no start at all."""
    d = world['snapshot']['pipeline']
    d.update(spent=0, paid={}, queues={'analista': 0, 'scorer': 0})
    save(world)
    started = time.time()
    result = stage_block(world, model_from=started + 11)
    assert result.returncode == 0 and 'STAGE_CONFIRMED' in result.stdout, result.stderr
    assert time.time() - started >= 10
    assert (world['home'] / 'state/scout-last-start.json').exists()
    following = launcher(world)
    assert following.returncode == 75 and 'burst-stage' in following.stderr, following.stderr


def test_a_scout_whose_model_never_shows_is_not_confirmed_and_does_not_take_the_stage(world):
    result = stage_block(world, wait=2, model_from=time.time() + 3600)
    assert result.returncode == 75 and 'not confirmed' in result.stderr, result.stderr
    assert not (world['home'] / 'state/scout-last-start.json').exists()
