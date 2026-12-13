"""Independent acceptance audit: adversarial public-API and process boundaries.

These tests retain their failures until the implementation is corrected. They do
not narrow the mission's requirements to the current implementation.
"""
from __future__ import annotations
import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
import numpy as np
import pytest
from flexor_v1.engine import Engine
from flexor_v1.controller import Coordinator
from flexor_v1.inference import finite
from flexor_v1.util import digest

ROOT=Path(__file__).resolve().parents[2]
AUDIT=[]


def observed(name,actual,expected,ok):
    AUDIT.append({'check':name,'actual':actual,'expected':expected,'status':'passed' if ok else 'failed'})
    assert ok, f'{name}: actual={actual}; expected={expected}'


@pytest.fixture(scope='session',autouse=True)
def receipts():
    yield
    path=ROOT/'runs'/('contract_audit_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.json')
    path.write_text(json.dumps({'checks':AUDIT,'passed':sum(r['status']=='passed' for r in AUDIT),'failed':sum(r['status']=='failed' for r in AUDIT)},indent=2,allow_nan=False)+'\n')


@pytest.fixture
def location():
    p=ROOT/'runs'/'contract_audit_sessions'/uuid.uuid4().hex
    p.mkdir(parents=True)
    return p


def base(p=.2):
    return {'operations':[{'kind':'variable','id':'A','domain':[0,1]},{'kind':'factor','id':'prior:A','axes':['A'],'values':[1-p,p]}],'assumptions':['stipulated prior']}


def observation():
    return {'operations':[{'kind':'finite_observation','id':'reading','axes':['A'],'values':[1.,9.],'dependence':'independent'}]}


def engine_at(location):
    e=Engine(location)
    assert e.ingest(base(),event_id='prior')['status']=='exact'
    return e


def probability(e):
    a=e.ask({'operation':'marginal','targets':['A'],'arguments':{'state':1}})
    assert a['status']=='exact',a
    return a['results'][0]['payload']['value']


def proposal(e,ref='worker_view',key='proposal'):
    snap=e.store.snapshot('demo');rid=snap['derived']['finite'][0];r=snap['records'][rid]
    return {'proposal_id':key,'idempotency_key':key,'producer':{'worker':'audit'},'base_revision':snap['revision'],'world':'demo',
        'read_set':[{'ref':rid,'version':r['version'],'digest':r['digest']}],'input_event_ids':['prior'],
        'operations':[{'kind':'publish_view','ref':ref,'view_kind':'response_cache','expected_version':0,'payload':copy.deepcopy(snap['records']['response:'+rid]['payload'])}],
        'derivation':{'operator':'response.build','operator_version':'1','parents':[rid]}}


def gaussian():
    return {'operations':[{'kind':'gaussian_model','id':'tank','initial_mean':[0.],'initial_cov':[[1.]],'A':[[1.]],'Q':[[.25]],'H':[[1.]],'R':[[.75]],'unit':'L'}]}


@pytest.mark.parametrize('kind',['gaussian_observation','regression_observation'])
def test_I01_wrong_existing_model_type_cannot_succeed_silently(location,kind):
    e=engine_at(location);before=e.store.snapshot('demo')
    op={'kind':kind,'id':'bad','model':'prior:A','dependence':'independent'}
    if kind=='gaussian_observation':op.update(time=1,value=[4.],unit='L')
    else:op.update(x=[1.],y=4.,x_units=['1'],y_unit='V')
    outcome=e.ingest({'operations':[op]},event_id='wrong-model')
    observed('I01 '+kind+' wrong model',outcome['status'],'rejected/unsupported',outcome['status'] in {'rejected','unsupported'})
    assert e.store.snapshot('demo')==before


@pytest.mark.parametrize('addition',[
    {'valid_time':{'kind':'instant','value':'1900-01-01T00:00:00Z'}},
    {'perspective':'unregistered_observer'},
    {'conditions':{'A':1}},
])
def test_I02_query_scope_and_conditions_must_not_be_silently_ignored(location,addition):
    e=engine_at(location);assert e.ingest(gaussian(),event_id='process')['status']=='exact'
    query={'operation':'forecast','targets':['tank'],'arguments':{'steps':1},**addition}
    outcome=e.ask(query)
    observed('I02 unsupported query field '+next(iter(addition)),outcome['status'],'unsupported/rejected/ambiguous',outcome['status'] in {'unsupported','rejected','ambiguous'})
    assert outcome['results'][0]['payload'] is None


def test_I03_core_computes_with_no_linguistic_labels():
    variables=[{'id':str(i),'domain':[0,1]} for i in range(2)]
    factors=[{'id':'0','axes':['0','1'],'values':[[.45,.05],[.05,.45]],'role':'distribution'},
        {'id':'1','axes':['1'],'values':[.1,.9],'role':'likelihood'}]
    result=finite.infer(variables,factors)['components'][0]
    answer=finite.marginal(result,['0'])['probabilities'][1]
    observed('I03 labels withheld numeric answer',answer,.82,abs(answer-.82)<1e-12)


@pytest.mark.parametrize('bad_kind',['malformed','false_anchor','empty_reads','foreign_source'])
def test_I22_coordinator_checks_view_semantics_dependencies_and_source_scope(location,bad_kind):
    e=engine_at(location);p=proposal(e)
    if bad_kind=='malformed':p['operations'][0]['payload']={'anchor':{},'baseline':[9.],'jacobian':[[float(7)]]}
    elif bad_kind=='false_anchor':p['operations'][0]['payload']['anchor']={'belief_digest':'not the current belief','model_version':'finite-v1','basis_version':'ordered-domains-v1'}
    elif bad_kind=='empty_reads':p['read_set']=[]
    else:
        assert e.ingest(base(.7),world='other',event_id='foreign')['status']=='exact'
        p['input_event_ids']=['foreign']
    before=e.store.snapshot('demo')
    try:outcome=Coordinator(e).accept(p)
    except Exception as exc:
        pytest.fail(f'Coordinator must return a typed rejection, not {type(exc).__name__}: {exc}')
    observed('I22 reject '+bad_kind,outcome['status'],'rejected/stale/unsupported',outcome['status'] in {'rejected','stale','unsupported'})
    assert e.store.snapshot('demo')==before


def test_I22_coordinator_unrelated_revision_can_rebase_valid_readset(location):
    e=engine_at(location);p=proposal(e)
    unrelated={'operations':[{'kind':'variable','id':'Z','domain':[0,1]},{'kind':'factor','id':'prior:Z','axes':['Z'],'values':[.4,.6]}]}
    assert e.ingest(unrelated,event_id='unrelated')['status']=='exact'
    r=Coordinator(e).accept(p)
    observed('I22 unrelated readset rebase',r['status'],'exact',r['status']=='exact')
    assert r['rebased'] is True and probability(e)==pytest.approx(.2)


CHILD_CRASH_CODE = r'''
import json,os,sqlite3,sys
from flexor_v1.engine import Engine
from flexor_v1.controller import Coordinator
request=json.load(sys.stdin)
original_connect=sqlite3.connect
armed=False
class CrashConnection(sqlite3.Connection):
    def execute(self,sql,*args,**kwargs):
        if armed and request['needle'] in sql:
            os._exit(91)
        return super().execute(sql,*args,**kwargs)
def connection(*args,**kwargs):
    kwargs['factory']=CrashConnection
    return original_connect(*args,**kwargs)
sqlite3.connect=connection
engine=Engine(request['store'])
armed=True
if request['mode']=='ingest':
    engine.ingest(request['document'],event_id='crash_observation')
else:
    Coordinator(engine).accept(request['proposal'])
os._exit(92)
'''


def crash(request):
    env=dict(os.environ)
    env['PYTHONPATH']=str(ROOT/'src')
    run=subprocess.run([sys.executable,'-c',CHILD_CRASH_CODE],input=json.dumps(request),capture_output=True,text=True,timeout=30,env=env)
    if run.returncode!=91:
        AUDIT.append({'check':'crash harness stderr','actual':run.stderr,'expected':'explicit injected process exit','status':'failed'})
    observed('actual process interruption at '+request['needle'],run.returncode,91,run.returncode==91)
    return run


def test_I07_I21_actual_process_death_rolls_back_uncommitted_state(location):
    e=engine_at(location);before=e.store.snapshot('demo')
    crash({'store':str(location),'mode':'ingest','needle':'INSERT INTO record_versions','document':observation()})
    fresh=Engine(location)
    observed('I21 old coherent snapshot after process death',fresh.store.snapshot('demo')['revision'],before['revision'],fresh.store.snapshot('demo')==before)
    assert fresh.store.event('crash_observation') is not None  # Durable raw intake is separate.
    assert probability(fresh)==pytest.approx(.2)


def test_I22_actual_process_death_cannot_split_proposal_commit_and_idempotency(location):
    e=engine_at(location);p=proposal(e);before=e.store.snapshot('demo')
    crash({'store':str(location),'mode':'proposal','needle':'INSERT INTO proposals','proposal':p})
    fresh=Engine(location);after=fresh.store.snapshot('demo')
    with fresh.store.connect() as db:
        stored=db.execute('SELECT receipt FROM proposals WHERE idempotency_key=?',(p['idempotency_key'],)).fetchone()
    has_view='worker_view' in after['records']
    observed('I22 proposal+state atomic visibility',{'view':has_view,'receipt':stored is not None},'both absent or both present',has_view==(stored is not None))
    retry=Coordinator(fresh).accept(p)
    observed('I22 retry after lost worker acknowledgement',retry['status'],'exact',retry['status']=='exact')
    if has_view:assert retry.get('idempotent') is True and fresh.store.snapshot('demo')['revision']==after['revision']
    else:assert fresh.store.snapshot('demo')['revision']>before['revision']
    assert fresh.store.snapshot('demo')['records']['worker_view']['version']==1
    assert probability(fresh)==pytest.approx(.2)


def test_I07_snapshot_without_source_ledger_cannot_retract(location):
    original=engine_at(location/'original')
    assert original.ingest(observation(),event_id='observation')['status']=='exact'
    snapshot=original.store.snapshot('demo')
    archive_free=Engine(location/'snapshot_only')
    candidate=copy.deepcopy(snapshot)
    archive_free.store.publish(candidate,candidate['active_events'],0,{'operation':'test_snapshot_import','changed':list(candidate['records'])})
    before=archive_free.store.snapshot('demo')
    result=archive_free.retract('observation')
    observed('I07 no source ledger retraction',result['status'],'unsupported',result['status']=='unsupported')
    assert archive_free.store.snapshot('demo')==before


def test_I15_two_histories_same_evidence_order_and_derived_rebuild(location):
    values=[]
    for order in [(('one',3.),('two',5.)),(('two',5.),('one',3.))]:
        e=engine_at(location/order[0][0])
        for name,lr in order:
            doc={'operations':[{'kind':'finite_observation','id':name,'axes':['A'],'values':[1.,lr],'dependence':'independent'}]}
            assert e.ingest(doc,event_id=name)['status']=='exact'
        values.append(probability(e))
        before=e.store.snapshot('demo')
        for _ in range(3):
            e.ask({'operation':'response','targets':['A'],'arguments':{'delta':{'A':.001}}})
            e.ask({'operation':'moments','targets':['A'],'arguments':{'fields':{}}})
        assert e.store.snapshot('demo')==before
    observed('I15 evidence histories agree',values,[15/19,15/19],np.allclose(values,[15/19,15/19]))


@pytest.mark.parametrize('variant',['belief','gaussian','posterior','moment','response','diffusion','sort'])
def test_publication_validates_actual_derived_payloads_before_blob_or_state_write(location,variant):
    from flexor_v1.errors import FlexorError
    e=engine_at(location)
    if variant=='gaussian':
        assert e.ingest(gaussian(),event_id='process')['status']=='exact'
    if variant=='posterior':
        model={'kind':'regression_model','id':'cal','prior':{'mean':[0.],'precision':[[1.]],'shape':2.,'scale':1.},'features':['intercept'],'feature_units':['1'],'y_unit':'V','shared_scope':'device'}
        assert e.ingest({'operations':[model]},event_id='calibration')['status']=='exact'
    before=e.store.snapshot('demo');candidate=copy.deepcopy(before)
    rid=before['derived']['finite'][0]
    if variant=='belief':candidate['records'][rid]['payload']['probabilities']=[.1,.9]
    elif variant=='gaussian':candidate['records']['state:tank']['payload']['cov']=[[-1.]]
    elif variant=='posterior':candidate['records']['parameters:cal']['payload']['scale']=100.
    elif variant=='moment':candidate['records']['moments:'+rid]['payload']['coordinate']='undeclared_basis'
    elif variant=='response':candidate['records']['response:'+rid]['payload']['jacobian']=[[5.]]
    elif variant=='diffusion':candidate['routing']['hierarchy']['levels'][0]['C'][0][0]+=1.
    else:candidate['records'][rid]['sort']='valuation'
    blobs_before=set(e.store.blobs.glob('*.npy'))
    with pytest.raises(FlexorError):
        e.store.publish(candidate,candidate['active_events'],before['revision'],{'operation':'audit_corrupt_derived','changed':[rid]})
    observed('publication rejects '+variant,e.store.snapshot('demo')['revision'],before['revision'],e.store.snapshot('demo')==before)
    assert set(e.store.blobs.glob('*.npy'))==blobs_before


def test_I03_unit_conversion_occurs_in_public_measurement_path(location):
    values=[]
    for name,value,unit in [('metres',1.,'m'),('centimetres',100.,'cm')]:
        e=Engine(location/name)
        doc=gaussian();doc['operations'][0]['unit']='m'
        assert e.ingest(doc,event_id='model')['status']=='exact'
        observation={'operations':[{'kind':'gaussian_observation','id':'measurement','model':'tank','time':1,'value':[value],'unit':unit,'dependence':'independent'}]}
        assert e.ingest(observation,event_id='observation')['status']=='exact'
        values.append(e.ask({'operation':'forecast','targets':['tank'],'arguments':{'steps':0}})['results'][0]['payload']['mean'][0])
    observed('I03 physical-unit observation equivalence',values,[.625,.625],np.allclose(values,[.625,.625]))


def test_I06_equal_raw_bytes_can_be_independent_event_identities(location):
    e=engine_at(location)
    for name in ('first','second'):
        doc={'operations':[{'kind':'finite_observation','id':name,'axes':['A'],'values':[1.,9.],'dependence':'independent'}]}
        assert e.ingest(doc,event_id=name,raw_text='The independent sensor reading has likelihood weights 1 and 9.')['status']=='exact'
    first,second=e.store.event('first'),e.store.event('second')
    assert first['raw_digest']==second['raw_digest']
    observed('I06 equal bytes separate independent sources',probability(e),81/85,abs(probability(e)-81/85)<1e-12)


def test_ontology_all_nine_sorts_five_roles_and_nary_relation_are_persistent(location):
    e=Engine(location)
    model={'kind':'regression_model','id':'cal','prior':{'mean':[0.],'precision':[[1.]],'shape':2.,'scale':1.},'features':['intercept'],'feature_units':['1'],'y_unit':'V','shared_scope':'device'}
    instance={'kind':'mechanism_instance','id':'reuse','model':'cal','role_map':{'intercept':'constant','output':'meter'},'feature_units':['1'],'y_unit':'V','shared_parameters':True,'shared_scope':'device'}
    ops=[{'kind':'entity','id':v,'entity_type':'device'} for v in ('one','two','three')]
    ops += [{'kind':'expression','id':'raw','text':'Synthetic source trace.'},
        {'kind':'variable','id':'A','domain':[0,1],'entity':'one'},
        {'kind':'factor','id':'prior:A','axes':['A'],'values':[.8,.2]},
        {'kind':'relation','id':'triple','predicate':'joint_participation','arguments':{'first':'one','second':'two','third':'three'}},
        {'kind':'constraint','id':'rule','mode':'norm','predicate':'prohibits','arguments':{'actor':'one','target':'two'},'text':'An explicit synthetic scoped constraint.'},
        {'kind':'valuation','id':'preference','agent':'one','target':'two','value':.5,'mode':'preference'},model,
        {'kind':'regression_observation','id':'reading','model':'cal','x':[1.],'y':2.,'x_units':['1'],'y_unit':'V','dependence':'independent'},instance]
    assert e.ingest({'operations':ops,'assumptions':['synthetic demonstration definitions']},event_id='ontology')['status']=='exact'
    state=e.store.snapshot('demo')
    sorts=sorted({r['sort'] for r in state['records'].values()});levels=sorted({r['level'] for r in state['records'].values()})
    expected=sorted(['referent','variable','relation','process','constraint','distribution','model','valuation','expression'])
    observed('all nine actual content sorts',sorts,expected,sorts==expected)
    observed('all five actual resolution roles',levels,['L0','L1','L2','L3','L4'],levels==['L0','L1','L2','L3','L4'])
    assert len(state['records']['triple']['payload']['arguments'])==3
    assert all(r['scope'].get('recorded_time') for r in state['records'].values())
    assert Engine(location).store.snapshot('demo')==state


def test_correlation_model_does_not_license_causal_relation(location):
    e=engine_at(location)
    assert e.ingest({'operations':[{'kind':'variable','id':'B','domain':[0,1]}]},event_id='other-variable')['status']=='exact'
    before=e.store.snapshot('demo')
    relation={'kind':'relation','id':'causal','predicate':'causes','arguments':{'cause':'A','effect':'B'},'causal_model':'prior:A'}
    out=e.ingest({'operations':[relation]},event_id='causal-claim')
    observed('causality requires a causal model',out['status'],'unsupported/rejected',out['status'] in {'unsupported','rejected'})
    assert e.store.snapshot('demo')==before


def test_I22_process_workers_measure_useful_compute_not_barrier_wait(location):
    from flexor_v1.controller_workers import exchange, Intermediate
    # One real bounded joint likelihood over twelve variables. This is the
    # admitted table workload, not a sleep, repeated loop, or synthetic padding.
    n=12
    states=np.indices((2,)*n)
    prior=np.full((2,)*n,1/(2**n))
    likelihood_values=1.+2.*states[0]+(states.sum(axis=0)%2)
    component={'axes':[f'x{i}' for i in range(n)],'domains':[[0,1] for _ in range(n)],
        'probabilities':prior.tolist(),'factor_ids':['bounded_joint_prior']}
    likelihood={'id':'bounded_joint_measurement','axes':component['axes'],'values':likelihood_values.tolist()}
    before=digest({'component':component,'likelihood':likelihood})
    sequential=exchange(component,likelihood,parallel=False)
    parallel=exchange(component,likelihood,parallel=True)
    (location/'actual_process_exchange.json').write_text(json.dumps({'sequential':sequential,'parallel':parallel},indent=2,allow_nan=False)+'\n')
    messages=[Intermediate.model_validate(m) for m in parallel['messages']]
    first=messages[:2]
    observed('I22 distinct numerical processes',[m.process_id for m in first],'two distinct child process IDs',
        len({m.process_id for m in first})==2 and all(m.process_id!=os.getpid() for m in first))
    observed('I22 useful computation overlap ns',parallel['overlap_ns'],'positive measured intersection',parallel['overlap_ns']>0)
    for m in messages:
        assert m.start_ns>=m.ready_ns and m.end_ns>m.start_ns and m.cpu_ns>0 and m.synchronization_excluded
    assert parallel['overlap_ns']==max(0,min(m.end_ns for m in first)-max(m.start_ns for m in first))
    assert messages[2].input_messages==[m.message_id for m in first]
    assert messages[2].consumed_payload_digests==[m.payload_digest for m in first]
    assert messages[3].input_messages==[messages[2].message_id]
    expected=prior*likelihood_values
    expected/=expected.sum()
    assert np.allclose(parallel['posterior']['probabilities'],expected,atol=1e-14,rtol=1e-12)
    assert np.allclose(parallel['posterior']['probabilities'],sequential['posterior']['probabilities'],atol=1e-14,rtol=1e-12)
    assert np.allclose(parallel['response']['baseline'],sequential['response']['baseline'],atol=1e-14,rtol=1e-12)
    assert digest({'component':component,'likelihood':likelihood})==before
    assert parallel['new_source_events']==0
