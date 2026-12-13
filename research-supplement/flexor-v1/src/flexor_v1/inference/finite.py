"""Exact finite factor inference with named axes and a preallocation cardinality cap.

Factors express an already admitted factorization. Source dependence validation
belongs to the ingestion coordinator. This module does not interpret labels.
"""
from __future__ import annotations
import json
import math
import time
import numpy as np
from scipy.special import logsumexp
from flexor_v1.errors import FlexorError
from ._validation import array, integer


def _key(value):
    if not isinstance(value, (str,int,float,bool,type(None))) or isinstance(value,float) and not math.isfinite(value):
        raise FlexorError('invalid_domain', 'Domain states must be finite JSON scalars.')
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def _domains(variables):
    result = {}
    for v in variables:
        vid, domain = v.get('id'), v.get('domain')
        if not isinstance(vid,str) or not vid or vid in result:
            raise FlexorError('variable_identity', 'Variable IDs must be unique nonempty strings.')
        if not isinstance(domain,list) or not domain:
            raise FlexorError('invalid_domain', f'{vid} requires a nonempty ordered domain.')
        keys = [_key(x) for x in domain]
        if len(set(keys)) != len(keys):
            raise FlexorError('invalid_domain', f'{vid} has duplicate states.')
        result[vid] = list(domain)
    return result


def _component(component):
    axes, domains = component['axes'], component['domains']
    if len(axes) != len(domains):
        raise FlexorError('invalid_shape', 'Component axis/domain lengths differ.')
    domain_map = _domains([{'id':a,'domain':d} for a,d in zip(axes,domains)])
    p = array(component['probabilities'], 'probabilities')
    if p.shape != tuple(map(len,domains)):
        raise FlexorError('invalid_shape', 'Component shape does not match named domains.')
    if np.any(p < 0) or not np.isclose(p.sum(),1.0,atol=1e-12,rtol=1e-10):
        raise FlexorError('invalid_distribution', 'Component probabilities must be nonnegative and normalized.')
    return list(axes), domain_map, p


def infer(variables, factors, max_states=4096):
    """Return connected joint tables, preserving input variable and domain order.

    A prior distribution or potential is required for each connected component;
    likelihood-only components cannot silently acquire a uniform prior. The log
    normalizer is that of the supplied product, not necessarily a calibrated
    probability of evidence when arbitrary potentials were supplied.
    """
    begin = time.perf_counter()
    max_states = integer(max_states,'max_states',1)
    domains = _domains(variables)
    roots = {a:a for a in domains}
    def root(a):
        while roots[a] != a:
            a = roots[a]
        return a
    checked, ids = [], set()
    for factor in factors:
        fid, axes = factor.get('id'), factor.get('axes')
        if not isinstance(fid,str) or not fid or fid in ids:
            raise FlexorError('factor_identity', 'Factors require unique nonempty IDs.')
        ids.add(fid)
        if not isinstance(axes,list) or not axes or len(set(axes)) != len(axes):
            raise FlexorError('invalid_axes', f'{fid} requires distinct named axes.')
        if any(a not in domains for a in axes):
            raise FlexorError('unknown_variable', f'{fid} references an unknown variable.')
        if factor.get('domains') is not None:
            supplied = factor['domains']
            expected = [domains[a] for a in axes]
            if json.dumps(supplied,sort_keys=True) != json.dumps(expected,sort_keys=True):
                raise FlexorError('domain_order_mismatch', f'{fid} domain order differs from its variable definitions.')
        shape = tuple(len(domains[a]) for a in axes)
        # Check before converting a potentially huge supplied list to a new array.
        if math.prod(shape) > max_states:
            raise FlexorError('state_budget_exceeded', f'{fid} exceeds the exact table budget.', 'unsupported', {'required_states':math.prod(shape),'max_states':max_states})
        values = array(factor.get('values'), f'{fid}.values')
        if values.shape != shape:
            raise FlexorError('factor_shape', f'{fid} shape {values.shape} must be {shape}.')
        if np.any(values < 0):
            raise FlexorError('negative_factor', f'{fid} has a negative weight.')
        role = factor.get('role')
        if role not in ('distribution','potential','likelihood'):
            raise FlexorError('factor_role', f'{fid} has an unsupported factor role.')
        if role == 'distribution' and not np.isclose(values.sum(),1.0,atol=1e-12,rtol=1e-10):
            raise FlexorError('not_normalized', f'{fid} distribution must sum to one.')
        for axis in axes[1:]:
            roots[root(axis)] = root(axes[0])
        checked.append((fid, axes, values, role))
    groups = {}
    for axis in domains:
        groups.setdefault(root(axis),[]).append(axis)
    components = []
    for axes in groups.values():
        shape = tuple(len(domains[a]) for a in axes)
        size = math.prod(shape)
        if size > max_states:
            raise FlexorError('state_budget_exceeded', 'Connected component exceeds the exact table budget.', 'unsupported', {'required_states':size,'max_states':max_states,'axes':axes})
        local = [f for f in checked if f[1][0] in axes]
        if not any(f[3] in ('distribution','potential') for f in local):
            raise FlexorError('missing_prior', f'Component {axes} has no declared prior factor.', 'unsupported')
        log_weights = np.zeros(shape,dtype=np.float64)
        for fid, fax, values, role in local:
            ordering = sorted(range(len(fax)),key=lambda i: axes.index(fax[i]))
            aligned = np.transpose(values,ordering)
            broadcast_shape = [1] * len(axes)
            for i in ordering:
                broadcast_shape[axes.index(fax[i])] = len(domains[fax[i]])
            with np.errstate(divide='ignore'):
                log_weights += np.log(aligned).reshape(broadcast_shape)
        log_z = float(logsumexp(log_weights))
        if not math.isfinite(log_z):
            raise FlexorError('zero_normalizer', 'All joint assignments have zero weight.', 'inconsistent', {'axes':axes,'factor_ids':[f[0] for f in local]})
        probabilities = np.exp(log_weights-log_z)
        probabilities /= probabilities.sum()  # Roundoff only, never epsilon smoothing.
        components.append({'axes':axes,'domains':[domains[a] for a in axes],
            'probabilities':probabilities.tolist(),'log_normalizer':log_z,
            'state_count':size,'factor_ids':[f[0] for f in local],
            'dtype':'float64','shape':list(shape),
            'normalizer_semantics':'normalizer_of_declared_factor_product'})
    return {'components':components,'state_count':sum(c['state_count'] for c in components),
        'max_states':max_states,'elapsed_ms':(time.perf_counter()-begin)*1000}


def marginal(component, targets):
    axes, domains, p = _component(component)
    if not isinstance(targets,(list,tuple)) or not targets or len(set(targets)) != len(targets) or any(a not in axes for a in targets):
        raise FlexorError('invalid_query_axes', 'Marginal targets must be known distinct axes.')
    retained = [a for a in axes if a in targets]
    omitted = tuple(i for i,a in enumerate(axes) if a not in targets)
    result = p.sum(axis=omitted) if omitted else p.copy()
    result = np.transpose(result,[retained.index(a) for a in targets])
    return {'axes':list(targets),'domains':[domains[a] for a in targets], 'probabilities':result.tolist(), 'dtype':'float64','shape':list(result.shape)}


def condition(component, conditions):
    """Ephemeral hard conditioning retaining all original axes and domain order."""
    axes, domains, p = _component(component)
    if not isinstance(conditions,dict):
        raise FlexorError('invalid_conditions','Conditions must map variable IDs to domain states.')
    mask = np.ones(p.shape,dtype=bool)
    for axis,value in conditions.items():
        if axis not in domains:
            raise FlexorError('unknown_variable',f'Unknown condition axis {axis}.')
        keys = [_key(v) for v in domains[axis]]
        if _key(value) not in keys:
            raise FlexorError('unknown_state',f'Unknown condition state for {axis}.')
        keep = np.arange(len(keys)) == keys.index(_key(value))
        shape = [1]*len(axes); shape[axes.index(axis)] = len(keys)
        mask &= keep.reshape(shape)
    weighted = p * mask
    normalizer = float(weighted.sum())
    if normalizer <= 0:
        raise FlexorError('zero_normalizer','The hypothetical condition has zero probability.','inconsistent')
    result = dict(component)
    result['probabilities'] = (weighted/normalizer).tolist()
    result['condition_probability'] = normalizer
    result['conditions'] = dict(conditions)
    result['ephemeral'] = True
    return result
