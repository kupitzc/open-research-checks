"""Small linear-Gaussian processes with explicit event steps and bounded replay."""
from __future__ import annotations
import math
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from flexor_v1.errors import FlexorError
from ._validation import array, symmetric, positive, integer, deduplicate


def validate_model(model):
    mean = array(model['initial_mean'],'initial_mean',1)
    n = len(mean)
    if n == 0:
        raise FlexorError('invalid_shape','A process needs at least one state axis.')
    cov = symmetric(model['initial_cov'],'initial_cov',n)
    A = array(model['A'],'A',2)
    if A.shape != (n,n):
        raise FlexorError('invalid_shape','A must map the declared state to itself.')
    Q = symmetric(model['Q'],'Q',n)
    H = array(model['H'],'H',2)
    if H.shape[1] != n or H.shape[0] == 0:
        raise FlexorError('invalid_shape','H must map state to a nonempty observation space.')
    R = symmetric(model['R'],'R',H.shape[0])
    start = integer(model.get('start_time',0),'start_time')
    step = positive(model.get('step',1),'step')
    unit = model.get('unit')
    if not isinstance(unit,str) or not unit:
        raise FlexorError('missing_units','Process model requires an explicit state unit (use 1 for dimensionless).')
    B = None
    if model.get('B') is not None:
        B = array(model['B'],'B',2)
        if B.shape[0] != n:
            raise FlexorError('invalid_shape','B must map control to state.')
    return {'mean':mean,'cov':cov,'A':A,'Q':Q,'H':H,'R':R,'B':B,'start':start,'step':step,'unit':unit}


def _predict(mean,cov,model,control=None):
    m = model['A']@mean
    if control is not None:
        if model['B'] is None:
            raise FlexorError('unknown_control_model','Control supplied without B.')
        u = array(control,'control',1)
        if u.shape != (model['B'].shape[1],):
            raise FlexorError('invalid_shape','Control dimension differs from B.')
        m = m+model['B']@u
    P = model['A']@cov@model['A'].T+model['Q']
    P = symmetric(P,'predicted_covariance',len(mean))
    if not np.all(np.isfinite(m)):
        raise FlexorError('nonfinite_prediction','Process prediction diverged.','failed')
    return m,P


def _update(mean,cov,value,model):
    H,R = model['H'],model['R']
    innovation = value-H@mean
    S = symmetric(H@cov@H.T+R,'innovation_covariance',len(value),definite=True)
    chol = cho_factor(S,lower=True)
    gain = cho_solve(chol,H@cov).T
    updated = mean+gain@innovation
    IKH = np.eye(len(mean))-gain@H
    updated_cov = symmetric(IKH@cov@IKH.T+gain@R@gain.T,'updated_covariance',len(mean))
    mahalanobis = float(innovation@cho_solve(chol,innovation))
    log_density = -.5*(len(value)*math.log(2*math.pi)+np.linalg.slogdet(S)[1]+mahalanobis)
    if not np.all(np.isfinite(updated)) or not math.isfinite(log_density):
        raise FlexorError('numeric_range_exceeded','Conditioned state or evidence exceeds float64 range.','unsupported')
    return updated,updated_cov,{'innovation':innovation.tolist(),'innovation_cov':S.tolist(),'gain':gain.tolist(),
        'mahalanobis_squared':mahalanobis,'predictive_log_density':float(log_density)}


def replay(model, observations):
    """Rebuild chronologically from the initial state; arrivals may be out of order.

    Each integer time is a step index, not elapsed physical units. ``step`` is
    metadata describing the duration for which the supplied A,Q are valid.
    ``through_time`` in the model permits prediction beyond the last observation.
    Same-time distinct observations are processed in deterministic event-ID order
    under the coordinator's conditionally independent measurement assumption.
    """
    checked = validate_model(model)
    unique = deduplicate(observations,['time','value'])
    for item in unique:
        t = integer(item['time'],'observation.time')
        if t < checked['start']:
            raise FlexorError('observation_before_initial','A retained observation precedes the replay anchor.','unsupported')
        value = array(item['value'],'observation.value',1)
        if value.shape != (checked['H'].shape[0],):
            raise FlexorError('observation_dimension','Measurement dimension differs from H.')
    unique = sorted(unique,key=lambda x:(x['time'],x['event_id']))
    end = max([checked['start']]+[o['time'] for o in unique])
    if model.get('through_time') is not None:
        end = max(end,integer(model['through_time'],'through_time'))
    max_steps = integer(model.get('max_steps',10000),'max_steps',1)
    if end-checked['start'] > max_steps or len(unique) > max_steps:
        raise FlexorError('temporal_budget_exceeded','Chronological replay exceeds configured work budget.','unsupported')
    mean,cov,current = checked['mean'].copy(),checked['cov'].copy(),checked['start']
    trace = []
    by_time = {}
    for event in unique:
        by_time.setdefault(event['time'],[]).append(event)
    controls = model.get('controls',{})
    for time in range(current,end+1):
        if time > current:
            control = controls.get(str(time),controls.get(time))
            mean,cov = _predict(mean,cov,checked,control)
            trace.append({'operation':'predict','time':time,'mean':mean.tolist(),'cov':cov.tolist(),'new_evidence':False})
        for event in by_time.get(time,[]):
            prior_mean,prior_cov = mean.copy(),cov.copy()
            mean,cov,diagnostics = _update(mean,cov,array(event['value'],'value',1),checked)
            trace.append({'operation':'observe','event_id':event['event_id'],'time':time,
                'prior_mean':prior_mean.tolist(),'prior_cov':prior_cov.tolist(),
                'mean':mean.tolist(),'cov':cov.tolist(),**diagnostics})
    return {'mean':mean.tolist(),'cov':cov.tolist(),'time':end,'trace':trace,
        'evidence_ids':[e['event_id'] for e in unique], 'unit':checked['unit'],'step':checked['step'],
        'dtype':'float64','state_dimension':len(mean),'replay_from':checked['start'],
        'model_version':model.get('version',1),'log_evidence':math.fsum(t.get('predictive_log_density',0.) for t in trace)}


def forecast(state, model, steps=1, observation=False):
    """Pure prediction: never mutates state, advances evidence or admits a source."""
    checked = validate_model(model)
    steps = integer(steps,'steps',0)
    if steps > integer(model.get('max_steps',10000),'max_steps',1):
        raise FlexorError('temporal_budget_exceeded','Forecast exceeds configured horizon.','unsupported')
    mean = array(state['mean'],'state.mean',1)
    if mean.shape != checked['mean'].shape:
        raise FlexorError('invalid_shape','Forecast state dimension differs from model.')
    cov = symmetric(state['cov'],'state.cov',len(mean))
    time = integer(state['time'],'state.time')
    controls = model.get('controls',{})
    for i in range(1,steps+1):
        mean,cov = _predict(mean,cov,checked,controls.get(str(time+i),controls.get(time+i)))
    if observation:
        mean,cov = checked['H']@mean, checked['H']@cov@checked['H'].T+checked['R']
        cov = symmetric(cov,'forecast_observation_cov',len(mean))
    return {'mean':mean.tolist(),'cov':cov.tolist(),'time':time+steps,'unit':checked['unit'],
        'step':checked['step'],'query_kind':'measured_reading' if observation else 'latent_state',
        'evidence_ids':list(state.get('evidence_ids',[])),'new_evidence':False,'dtype':'float64'}
