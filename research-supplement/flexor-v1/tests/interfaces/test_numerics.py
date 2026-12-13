"""Independent numerical boundary checks for I03/I05–08/I18–20.

The production modules cannot import this file or the expected-value fixtures.
"""
from __future__ import annotations
import copy
from fractions import Fraction
import itertools
import json
import math
from pathlib import Path
import time
import numpy as np
import pytest
from scipy.stats import t
from flexor_v1.errors import FlexorError
from flexor_v1.inference import finite,learning,temporal,mechanisms

ROOT=Path(__file__).resolve().parents[2]
RECEIPTS=[]


def check(label,actual,expected,atol=1e-12):
    ok=bool(np.allclose(actual,expected,rtol=1e-10,atol=atol))
    RECEIPTS.append({'check':label,'actual':np.asarray(actual).tolist(),'expected':np.asarray(expected).tolist(),'atol':atol,'rtol':1e-10,'status':'pass' if ok else 'fail'})
    assert ok,label


@pytest.fixture(scope='session',autouse=True)
def write_numeric_receipts():
    yield
    destination=ROOT/'runs'/('numerics_checks_'+str(time.time_ns())+'.json')
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(json.dumps({'kind':'numeric_assertion_receipts','created_unix':time.time(),'checks':RECEIPTS},indent=2,allow_nan=False)+'\n')


def one(prior=.2,likes=()):
    factors=[{'id':'prior','axes':['a'],'values':[1-prior,prior],'role':'distribution'}]
    factors += [{'id':f'e{i}','axes':['a'],'values':list(v),'role':'likelihood'} for i,v in enumerate(likes)]
    return finite.infer([{'id':'a','domain':[0,1]}],factors)['components'][0]


def test_I05_bayes_and_reverse_diagnostic():
    posterior=one(.2,[(1,9)])
    check('I05 Bernoulli LR9',posterior['probabilities'][1],float(Fraction(9,13)))
    check('I05 normalized',sum(posterior['probabilities']),1.)
    joint=mechanisms.binary_sensor(.2,.9,.1,'latent','reading');joint['id']='sensor'
    comp=finite.infer([{'id':a,'domain':[0,1]} for a in ['latent','reading']],[joint])['components'][0]
    result=finite.marginal(finite.condition(comp,{'reading':1}),['latent'])
    check('I05 consequence updates latent cause',result['probabilities'][1],9/13)


def test_I06_I07_multiple_factors_and_reference_retraction():
    check('I06 two factors',one(.2,[(1,9),(1,9)])['probabilities'][1],81/85)
    check('I07 one factor removed',one(.2,[(1,9)])['probabilities'][1],9/13)
    check('I07 both removed',one(.2)['probabilities'][1],.2)


def test_I08_zero_and_rare_evidence():
    with pytest.raises(FlexorError) as err: one(0,[(0,1)])
    assert err.value.status=='inconsistent' and err.value.reason_code=='zero_normalizer'
    high=one(.001,[(1,10000)])['probabilities'][1]
    low=one(.00001,[(1,10000)])['probabilities'][1]
    check('I08 rare prior .001',high,10000/10999)
    check('I08 rare prior .00001',low,10000/109999)
    check('I08 amplification',high-low,10000/10999-10000/109999)


def test_I03_named_axes_and_mixed_cardinality_enumeration():
    variables=[{'id':'a','domain':['red','blue']},{'id':'b','domain':[10,20,30]},{'id':'c','domain':[False,True]}]
    factors=[{'id':'ab','axes':['a','b'],'values':[[.1,.15,.05],[.2,.3,.2]],'role':'distribution'},
      {'id':'cb','axes':['c','b'],'values':[[1.,2.,3.],[4.,3.,2.]],'role':'potential'}]
    inferred=finite.infer(variables,factors)['components'][0]
    table=np.zeros((2,3,2))
    for a,b,c in itertools.product(range(2),range(3),range(2)):
        table[a,b,c]=factors[0]['values'][a][b]*factors[1]['values'][c][b]
    table/=table.sum()
    check('mixed cardinality exhaustive oracle',inferred['probabilities'],table)
    reordered=finite.marginal(inferred,['c','a'])
    check('requested marginal order',reordered['probabilities'],table.sum(axis=1).T)
    variables2=[variables[2],variables[0],variables[1]]
    reversed_axes=finite.infer(variables2,factors)['components'][0]
    check('variable order equivariance',reversed_axes['probabilities'],table.transpose(2,0,1))
    factors2=copy.deepcopy(factors);factors2[0]['axes']=['b','a'];factors2[0]['values']=np.asarray(factors[0]['values']).T.tolist()
    check('factor order equivariance',finite.infer(variables,factors2)['components'][0]['probabilities'],table)


@pytest.mark.parametrize('bad,reason',[
 ({'id':'p','axes':['a'],'values':[.6,.6],'role':'distribution'},'not_normalized'),
 ({'id':'p','axes':['missing'],'values':[.5,.5],'role':'distribution'},'unknown_variable'),
 ({'id':'p','axes':['a'],'values':[float('nan'),.5],'role':'distribution'},'nonfinite'),
 ({'id':'p','axes':['a'],'values':[-.1,1.1],'role':'distribution'},'negative_factor'),
 ({'id':'p','axes':['a'],'values':[[.5,.5]],'role':'distribution'},'factor_shape'),
 ({'id':'p','axes':['a'],'values':[.5,.5],'role':'distribution','domains':[[1,0]]},'domain_order_mismatch')])
def test_I01_invalid_factor_boundaries(bad,reason):
    with pytest.raises(FlexorError) as err:finite.infer([{'id':'a','domain':[0,1]}],[bad])
    assert err.value.reason_code==reason


def test_budget_before_joint_allocation_and_disconnected_components():
    variables=[{'id':f'v{i}','domain':[0,1]} for i in range(13)]
    factors=[{'id':f'f{i}','axes':[f'v{i}',f'v{i+1}'],'values':[[.25,.25],[.25,.25]],'role':'distribution'} for i in range(12)]
    with pytest.raises(FlexorError) as err:finite.infer(variables,factors)
    assert err.value.status=='unsupported' and err.value.details['required_states']==8192
    factors=[{'id':f'f{i}','axes':[f'v{i}'],'values':[.25,.75],'role':'distribution'} for i in range(13)]
    result=finite.infer(variables,factors)
    assert len(result['components'])==13 and result['state_count']==26
    check('disconnected component retained',result['components'][12]['probabilities'],[.25,.75])
    with pytest.raises(FlexorError,match='prior'):finite.infer([{'id':'a','domain':[0,1]}],[])


PRIOR={'mean':[0.],'precision':[[1.]],'shape':2.,'scale':1.}
OBS=[{'event_id':'o1','x':[1.],'y':1.},{'event_id':'o3','x':[1.],'y':3.}]


def test_I19_independent_rational_fixture():
    state=learning.posterior(PRIOR,OBS)
    for field,expected in [('mean',[4/3]),('precision',[[3.]]),('shape',3.),('scale',10/3)]:check('I19 '+field,state[field],expected)
    pred=learning.predict(state,[1.])
    for field,expected in [('df',6.),('location',4/3),('scale_squared',40/27),('variance',20/9)]:check('I19 predictive '+field,pred[field],expected)
    check('I19 interval reference',pred['interval95'],t.ppf([.025,.975],6,loc=4/3,scale=math.sqrt(40/27)))
    latent=learning.predict(state,[1.],observation=False)
    check('I19 latent mean scale',latent['scale_squared'],10/27)
    retracted=learning.posterior(PRIOR,OBS[:1])
    for field,expected in [('mean',[.5]),('precision',[[2.]]),('shape',2.5),('scale',1.25)]:check('I19 retract '+field,retracted[field],expected)


def test_I19_source_identity_and_streaming():
    state=learning.posterior(PRIOR,OBS)
    duplicate=learning.posterior(PRIOR,OBS+OBS)
    assert duplicate['n']==2
    check('I19 source dedup',duplicate['mean'],state['mean'])
    different=copy.deepcopy(OBS[0]);different['y']=9
    with pytest.raises(FlexorError) as err:learning.posterior(PRIOR,OBS+[different])
    assert err.value.reason_code=='event_identity_conflict'
    same_bytes=copy.deepcopy(OBS[0]);same_bytes['event_id']='independent'
    assert learning.posterior(PRIOR,OBS+[same_bytes])['n']==3
    sequential=learning.posterior(learning.posterior(PRIOR,OBS[:1]),OBS[1:])
    for field in ['mean','precision','shape','scale']:check('I19 sequential '+field,sequential[field],state[field])
    reversed_state=learning.posterior(PRIOR,list(reversed(OBS)))
    check('I19 order independence',reversed_state['mean'],state['mean'])
    score=learning.prequential(PRIOR,OBS)
    check('I19 prequential=batch evidence',score['log_score'],score['batch_log_evidence'])


def test_I19_seeded_multivariate_and_collinear():
    rng=np.random.default_rng(20261130)
    X=np.column_stack([np.ones(40),rng.normal(size=40),rng.normal(size=40)])
    y=X@np.array([1.,2.,-.5])+rng.normal(scale=.3,size=40)
    prior={'mean':[0.,0.,0.],'precision':np.eye(3).tolist(),'shape':2.,'scale':1.}
    obs=[{'event_id':f'r{i}','x':x.tolist(),'y':float(v)} for i,(x,v) in enumerate(zip(X,y))]
    post=learning.posterior(prior,obs)
    precision=np.eye(3)+X.T@X
    mean=np.linalg.inv(precision)@(X.T@y)  # Independent direct formula in evaluator only.
    scale=1+.5*(y@y-mean@precision@mean)
    check('I19 multivariate precision',post['precision'],precision)
    check('I19 multivariate mean',post['mean'],mean)
    check('I19 multivariate scale',post['scale'],scale)
    current=prior
    for row in obs:current=learning.posterior(current,[row])
    check('I19 multivariate sequential mean',current['mean'],mean)
    check('I19 multivariate sequential scale',current['scale'],scale)
    check('I19 multivariate predictive evidence',learning.prequential(prior,obs)['evidence_gap'],0.,atol=1e-10)
    shuffled=[obs[i] for i in rng.permutation(len(obs))]
    check('I19 shuffled mean',learning.posterior(prior,shuffled)['mean'],mean)
    collinear=[dict(o,x=[1.,o['x'][1],o['x'][1]]) for o in obs]
    assert np.linalg.eigvalsh(learning.posterior(prior,collinear)['precision']).min()>0
    with pytest.raises(FlexorError):learning.posterior(prior,[{'event_id':'bad','x':[1.],'y':2.}])
    with pytest.raises(FlexorError):learning.posterior(dict(prior,precision=[[1,0,0],[0,-1,0],[0,0,1]]),[])


MODEL={'initial_mean':[0.],'initial_cov':[[1.]],'A':[[1.]],'Q':[[.25]],'H':[[1.]],'R':[[.75]],'start_time':0,'step':1.,'unit':'m'}
T_OBS=[{'event_id':'y1','time':1,'value':[2.]}]


def test_I18_kalman_fixture_prediction_observation():
    state=temporal.replay(MODEL,T_OBS)
    prediction=state['trace'][0];update=state['trace'][1]
    for label,actual,expected in [('pred variance',prediction['cov'],[[1.25]]),('innovation variance',update['innovation_cov'],[[2.]]),('gain',update['gain'],[[.625]]),('posterior mean',state['mean'],[1.25]),('posterior variance',state['cov'],[[15/32]])]:check('I18 '+label,actual,expected)
    before=copy.deepcopy(state)
    latent=temporal.forecast(state,MODEL)
    reading=temporal.forecast(state,MODEL,observation=True)
    check('I18 next latent variance',latent['cov'],[[23/32]])
    check('I18 next observed variance',reading['cov'],[[47/32]])
    assert state==before
    assert temporal.forecast(state,MODEL)==latent
    duplicate=temporal.replay(MODEL,T_OBS+T_OBS)
    check('I18 duplicate source',duplicate['mean'],state['mean'])
    assert len(duplicate['evidence_ids'])==1
    missing=temporal.replay(dict(MODEL,through_time=1),[])
    check('I18 missing observation mean',missing['mean'],[0.])
    check('I18 missing observation variance',missing['cov'],[[1.25]])


def test_I18_late_correction_model_reinterpretation_and_controls():
    records=T_OBS+[{'event_id':'y2','time':2,'value':[3.]}]
    ordered=temporal.replay(MODEL,records)
    late=temporal.replay(MODEL,list(reversed(records)))
    check('I18 chronological replay mean',late['mean'],ordered['mean'])
    check('I18 chronological replay covariance',late['cov'],ordered['cov'])
    corrected=temporal.replay(MODEL,[{'event_id':'new-y1','time':1,'value':[-2.]},records[1]])
    assert corrected['mean']!=ordered['mean']
    calibration=temporal.replay(dict(MODEL,H=[[2.]]),records)
    assert calibration['mean']!=ordered['mean']
    controls=temporal.replay(dict(MODEL,B=[[1.]],controls={'1':[3.]},through_time=1),[])
    check('control transition',controls['mean'],[3.])
    with pytest.raises(FlexorError):temporal.replay(dict(MODEL,Q=[[-.25]]),[])
    with pytest.raises(FlexorError):temporal.replay(MODEL,[{'event_id':'bad','time':-1,'value':[2.]}])
    with pytest.raises(FlexorError):temporal.forecast(ordered,MODEL,10001)


def test_I20_typed_reuse_and_unknown():
    roles={'feature':{'type':'quantity','unit':'m','direction':'input'},'reading':{'type':'quantity','unit':'m','direction':'output'}}
    target={'travel':roles['feature'],'gauge':roles['reading']}
    template={'id':'calibration','version':1,'family':'normal_inverse_gamma','roles':roles,'prior':PRIOR,'posterior':learning.posterior(PRIOR,OBS)}
    instance=mechanisms.instantiate(template,target,{'feature':'travel','reading':'gauge'},True,'same device and unchanged calibration')
    check('I20 shared posterior prediction',learning.predict(instance['parameter_state'],[1.])['location'],4/3)
    fresh=mechanisms.instantiate(template,target,{'feature':'travel','reading':'gauge'})
    check('I20 form-only fresh parameters',fresh['parameter_state']['mean'],[0.])
    with pytest.raises(FlexorError):mechanisms.instantiate(template,target,{},True,'same device')
    with pytest.raises(FlexorError):mechanisms.instantiate(template,target,{'feature':'gauge','reading':'travel'},True,'same device')
    with pytest.raises(FlexorError):mechanisms.instantiate(template,target,{'feature':'travel','reading':'gauge'},True)
    with pytest.raises(FlexorError) as err:mechanisms.instantiate(dict(template,family='imaginary'),target,{'feature':'travel','reading':'gauge'})
    assert err.value.reason_code=='unknown_mechanism'


def test_I20_joint_holdout_scores_and_negative_transfer():
    trained=learning.posterior(PRIOR,OBS)
    opposite=learning.posterior(PRIOR,[{'event_id':'negative1','x':[1.],'y':-1.},{'event_id':'negative3','x':[1.],'y':-3.}])
    holdout=[{'event_id':'h1','x':[1.],'y':-2.},{'event_id':'h2','x':[1.],'y':-2.5}]
    scores=mechanisms.score_regression_candidates([{'id':'familiar','posterior':trained},{'id':'mismatch','posterior':opposite}],holdout)
    assert scores['selected']=='mismatch' and scores['unresolved']['probability'] is None
    check('I20 candidate probabilities sum',sum(x['conditional_candidate_probability'] for x in scores['candidates']),1.)
    with pytest.raises(FlexorError):mechanisms.score_regression_candidates([{'id':'bad','posterior':trained}],OBS)
    process=dict(MODEL,initial_mean=[4.],initial_cov=[[.01]],Q=[[.01]],R=[[.01]])
    wrong=dict(process,A=[[-1.]])
    comparison=mechanisms.score_temporal_candidates([{'id':'correct','model':process},{'id':'wrong_sign','model':wrong}],[{'event_id':'known','time':1,'value':[4.]}])
    assert comparison['selected']=='correct'
    assert comparison['candidates'][0]['conditional_candidate_probability']>.999


def test_serializable_no_nonfinite_results():
    weak={'mean':[0.],'precision':[[1.]],'shape':.5,'scale':1.}
    prediction=learning.predict(learning.posterior(weak,[]),[1.])
    assert prediction['variance'] is None
    json.dumps(prediction,allow_nan=False)
    degenerate=learning.predict(learning.posterior(PRIOR,OBS),[0.],observation=False)
    assert degenerate['degenerate'] and degenerate['interval95']==[0.,0.]


def test_independent_packet_expected_values():
    fixtures=json.loads((ROOT/'fixtures/expected_values.json').read_text())['fixtures']
    check('packet independent Bernoulli',one(.2,[(1,9)])['probabilities'][1],fixtures['bernoulli_likelihood_update']['posterior_one_factor']['decimal'])
    post=learning.posterior(PRIOR,OBS)
    expected=fixtures['normal_inverse_gamma_regression']['posterior']
    check('packet independent NIG mean',post['mean'][0],expected['mean']['decimal'])
    check('packet independent NIG scale',post['scale'],expected['scale']['decimal'])
    state=temporal.replay(MODEL,T_OBS)
    expected=fixtures['linear_gaussian_filter']
    check('packet independent Kalman mean',state['mean'][0],expected['posterior_mean']['decimal'])
    check('packet independent Kalman covariance',state['cov'][0][0],expected['posterior_variance']['decimal'])
