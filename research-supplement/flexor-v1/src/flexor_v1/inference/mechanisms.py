"""Typed, fixed mechanism registry with explicit reuse and predictive comparison.

This is parameter learning/reuse, not discovery of arbitrary programs or a
hierarchical cross-domain learner. An unresolved branch is always retained.
"""
from __future__ import annotations
import copy
import json
import math
import numpy as np
from scipy.special import logsumexp
from flexor_v1.errors import FlexorError
from . import learning, temporal

REGISTERED_FAMILIES = frozenset({'normal_inverse_gamma','linear_gaussian','binary_sensor','noisy_parity'})


def validate_mapping(source_roles, target_roles, role_mapping):
    """Require total, injective, role-preserving mapping; exact normalized units.

    The parent unit compiler may convert cm→m before this boundary. This kernel
    never changes a model's coefficients merely because units are dimensionally
    compatible. Each role has type, unit and direction metadata.
    """
    if not source_roles or not role_mapping or set(role_mapping) != set(source_roles):
        raise FlexorError('incomplete_role_mapping','Every declared source role must have a mapping.')
    if len(set(role_mapping.values())) != len(role_mapping):
        raise FlexorError('collapsed_role_mapping','Distinct mechanism roles must not collapse to one target.')
    for source,target in role_mapping.items():
        if target not in target_roles:
            raise FlexorError('unknown_role','Role mapping points to an absent target role.')
        src,dst = source_roles[source],target_roles[target]
        for field in ('type','unit','direction'):
            if not src.get(field) or not dst.get(field):
                raise FlexorError('incomplete_role_type',f'Role mapping requires {field}.')
            if src[field] != dst[field]:
                raise FlexorError('role_mismatch',f'Role {source} and {target} differ in {field}.', 'ambiguous', {'source':source,'target':target,'field':field})
    return {'mapping':dict(role_mapping),'status':'compatible','parameter_sharing_implied':False,
        'alignment_residual':0.0,'residual_semantics':'zero typed-role mismatches; not a predictive fit score'}


def instantiate(template, target_roles, role_mapping, share_parameters=False, assumption=None):
    """Return a serializable instance; never admit its predictions as evidence."""
    family = template.get('family')
    if family not in REGISTERED_FAMILIES:
        raise FlexorError('unknown_mechanism','No registered kernel implements this family.','unsupported',{'family':family,'unresolved':True})
    alignment = validate_mapping(template.get('roles',{}),target_roles,role_mapping)
    if share_parameters and not assumption:
        raise FlexorError('parameter_sharing_assumption_required','Parameter reuse requires an explicit same-parameter assumption.')
    if family == 'normal_inverse_gamma':
        if share_parameters:
            if not template.get('posterior'):
                raise FlexorError('missing_parameter_state','No learned posterior is available to share.','unsupported')
            state = copy.deepcopy(template['posterior'])
        else:
            if not template.get('prior'):
                raise FlexorError('missing_prior','Form-only transfer needs a declared fresh prior.','unsupported')
            state = learning.posterior(template['prior'],[])
    elif family == 'linear_gaussian':
        if not template.get('model'):
            raise FlexorError('missing_model','A process template requires explicit matrices.','unsupported')
        temporal.validate_model(template['model'])
        state = copy.deepcopy(template['model'])
    else:
        state = copy.deepcopy(template.get('parameters',{}))
        if not state:
            raise FlexorError('missing_model','A finite mechanism requires explicit parameters.','unsupported')
    return {'family':family,'mechanism_id':template.get('id'),'mechanism_version':template.get('version',1),
        'role_mapping':dict(role_mapping),'target_roles':copy.deepcopy(target_roles),'parameter_state':state,
        'sharing':'same_parameters' if share_parameters else 'form_only',
        'assumptions':[assumption] if share_parameters else [],'alignment':alignment,
        'alternatives':[{'kind':'familiar','status':'candidate'},{'kind':'mismatch','status':'retained'},{'kind':'unknown','status':'unresolved','probability':None}],
        'storage_bytes':len(json.dumps(template,allow_nan=False).encode())+len(json.dumps(role_mapping).encode())}


def _normalize_candidates(scores):
    if not scores:
        return {'status':'unsupported','reason_code':'no_supported_candidates','candidates':[],'unresolved':{'status':'unresolved','probability':None}}
    combined = np.asarray([row['log_score']+row['log_prior'] for row in scores])
    if not np.all(np.isfinite(combined)):
        raise FlexorError('invalid_model_score','Model scores must be finite.','failed')
    probabilities = np.exp(combined-logsumexp(combined))
    for row,p in zip(scores,probabilities):
        row['conditional_candidate_probability'] = float(p)
    ranked = sorted(scores,key=lambda row:row['conditional_candidate_probability'],reverse=True)
    return {'status':'exact','candidates':ranked,'selected':ranked[0]['id'],
        'probability_scope':'Conditional on this finite candidate list and supplied priors; unknown models are not assigned mass.',
        'unresolved':{'status':'unresolved','probability':None,'reason':'No generative likelihood/prior was specified for unknown mechanisms.'}}


def score_regression_candidates(candidates, observations):
    """Joint held-out predictive evidence, integrating shared parameter uncertainty.

    candidates: [{id,posterior,log_prior?}]. Predictions for multiple held-out rows
    are scored prequentially; multiplying prior marginal predictions would ignore
    their dependence through common uncertain parameters.
    """
    scores = []
    ids = set()
    for candidate in candidates:
        cid = candidate.get('id')
        if not isinstance(cid,str) or not cid or cid in ids:
            raise FlexorError('candidate_identity','Candidate IDs must be unique nonempty strings.')
        ids.add(cid)
        state = candidate['posterior']
        if set(state.get('evidence_ids',[])) & {o['event_id'] for o in observations}:
            raise FlexorError('training_data_reuse','Held-out scoring cannot reuse training observation IDs.')
        evidence = learning.prequential(state,observations)
        prior = float(candidate.get('log_prior',0.0))
        scores.append({'id':cid,'log_score':evidence['log_score'],'log_prior':prior,
            'method':'joint_posterior_predictive_prequential','scores':evidence['scores'],
            'n_holdout':len(evidence['scores'])})
    return _normalize_candidates(scores)


def score_temporal_candidates(candidates, observations):
    """Compare fixed process candidates using sequential predictive densities."""
    scores = []
    ids = set()
    for candidate in candidates:
        cid = candidate.get('id')
        if not isinstance(cid,str) or not cid or cid in ids:
            raise FlexorError('candidate_identity','Candidate IDs must be unique nonempty strings.')
        ids.add(cid)
        state = temporal.replay(candidate['model'],observations)
        scores.append({'id':cid,'log_score':state['log_evidence'],'log_prior':float(candidate.get('log_prior',0.)),
            'method':'kalman_innovation_predictive_evidence','state':state,
            'residuals':[row['innovation'] for row in state['trace'] if row['operation']=='observe']})
    return _normalize_candidates(scores)


def binary_sensor(prior_positive, sensitivity, false_positive, target='state', signal='signal'):
    """Compile a complete sensor definition to a normalized two-variable joint."""
    values = [prior_positive,sensitivity,false_positive]
    if any(isinstance(v,bool) or not math.isfinite(float(v)) or not 0 <= float(v) <= 1 for v in values):
        raise FlexorError('invalid_probability','Sensor probabilities must lie in [0,1].')
    p,s,f = map(float,values)
    if target == signal:
        raise FlexorError('collapsed_role_mapping','Target and signal must be different variables.')
    return {'axes':[target,signal],'domains':[[0,1],[0,1]],'values':[[(1-p)*(1-f),(1-p)*f],[p*(1-s),p*s]],'role':'distribution'}


def noisy_parity(axes, sign=1, reliability=1.0, max_states=4096):
    """Normalized spin-parity joint, ordered binary domains [0,1]."""
    if not axes or len(set(axes)) != len(axes) or sign not in (-1,1):
        raise FlexorError('invalid_parity','Parity needs distinct axes and sign ±1.')
    if 2**len(axes) > max_states:
        raise FlexorError('state_budget_exceeded','Parity table exceeds the configured budget.','unsupported')
    if not math.isfinite(float(reliability)) or not 0 <= reliability <= 1:
        raise FlexorError('invalid_probability','Parity reliability must lie in [0,1].')
    shape = (2,)*len(axes)
    values = np.empty(shape,dtype=float)
    for state in np.ndindex(shape):
        parity = math.prod(2*b-1 for b in state)
        values[state] = (float(reliability) if parity == sign else 1-float(reliability))/(2**(len(axes)-1))
    return {'axes':list(axes),'domains':[[0,1] for _ in axes],'values':values.tolist(),'role':'distribution'}
