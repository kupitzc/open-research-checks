"""Small numerical validators shared by the fixed registered kernels."""
from __future__ import annotations
import json
import math
import numpy as np
from flexor_v1.errors import FlexorError


def array(value, name, ndim=None):
    try:
        result = np.asarray(value, dtype=np.float64)
    except (TypeError, ValueError, OverflowError) as exc:
        raise FlexorError('invalid_numeric_array', f'{name} must be numeric.') from exc
    if ndim is not None and result.ndim != ndim:
        raise FlexorError('invalid_shape', f'{name} must have {ndim} dimensions.')
    if not np.all(np.isfinite(result)):
        raise FlexorError('nonfinite', f'{name} contains a nonfinite number.')
    return result


def positive(value, name):
    if isinstance(value, bool):
        raise FlexorError('invalid_parameter', f'{name} must be positive and finite.')
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise FlexorError('invalid_parameter', f'{name} must be positive and finite.') from exc
    if not math.isfinite(value) or value <= 0:
        raise FlexorError('invalid_parameter', f'{name} must be positive and finite.')
    return value


def integer(value, name, minimum=None):
    if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
        raise FlexorError('invalid_time_or_budget', f'{name} must be an integer.')
    value = int(value)
    if minimum is not None and value < minimum:
        raise FlexorError('invalid_time_or_budget', f'{name} must be at least {minimum}.')
    return value


def symmetric(value, name, n=None, definite=False):
    value = array(value, name, 2)
    if value.shape[0] != value.shape[1] or (n is not None and value.shape != (n,n)):
        raise FlexorError('invalid_shape', f'{name} must be a square matrix of the required size.')
    scale = max(1.0, float(np.linalg.norm(value, ord=2)))
    if not np.allclose(value, value.T, atol=1e-12 * scale, rtol=1e-12):
        raise FlexorError('not_symmetric', f'{name} is not symmetric.')
    value = (value + value.T) / 2
    eig = np.linalg.eigvalsh(value)
    if eig.size and float(eig.min()) < -1e-12 * scale:
        raise FlexorError('not_psd', f'{name} is not positive semidefinite.', details={'minimum_eigenvalue':float(eig.min())})
    if definite:
        try:
            np.linalg.cholesky(value)
        except np.linalg.LinAlgError as exc:
            raise FlexorError('not_positive_definite', f'{name} must be positive definite.') from exc
    return value


def deduplicate(observations, fields):
    """Deduplicate by observation identity, never by equal numeric bytes."""
    result, seen = [], {}
    for item in observations:
        event_id = item.get('event_id')
        if not isinstance(event_id, str) or not event_id:
            raise FlexorError('missing_event_id', 'An observation requires a nonempty event_id.')
        try:
            fingerprint = json.dumps({key:item[key] for key in fields}, sort_keys=True, allow_nan=False, separators=(',',':'))
        except (KeyError, TypeError, ValueError) as exc:
            raise FlexorError('invalid_observation', 'Observation fields must be finite JSON data.') from exc
        if event_id in seen:
            if seen[event_id] != fingerprint:
                raise FlexorError('event_identity_conflict', f'Observation {event_id} was reused with different content.')
            continue
        seen[event_id] = fingerprint
        result.append(item)
    return result
