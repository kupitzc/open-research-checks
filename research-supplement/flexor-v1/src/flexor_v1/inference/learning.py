"""Conjugate Normal–Inverse-Gamma regression with source-indexed sufficient data.

Inverse-gamma density: p(sigma2) proportional to sigma2**(-a-1)*exp(-b/sigma2).
Precision Lambda describes beta | sigma2 ~ N(mean, sigma2 * Lambda^-1).
"""
from __future__ import annotations
import math
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.special import gammaln
from scipy.stats import t
from flexor_v1.errors import FlexorError
from ._validation import array, symmetric, positive, deduplicate


def _prior(prior):
    mean = array(prior['mean'],'mean',1)
    if not mean.size:
        raise FlexorError('invalid_shape','A regression needs at least one declared feature.')
    precision = symmetric(prior['precision'],'precision',len(mean),definite=True)
    return mean, precision, positive(prior['shape'],'shape'), positive(prior['scale'],'scale')


def _observations(observations,p):
    unique = deduplicate(observations,['x','y'])
    X,y = [],[]
    for item in unique:
        x = array(item['x'],'features',1)
        yy = array(item['y'],'response',0)
        if x.shape != (p,):
            raise FlexorError('feature_dimension','Observation feature dimension differs from the model.')
        X.append(x);y.append(float(yy))
    return unique, np.asarray(X,dtype=np.float64).reshape((-1,p)),np.asarray(y,dtype=np.float64)


def posterior(prior, observations):
    """Recompute from retained contributions; no source-specific downdate fiction.

    ``observations`` must be conditionally independent under the declared model;
    that assumption is established by the coordinator. The posterior is itself
    an admissible prior for new, disjoint evidence, but its old source ledger must
    remain tracked by the coordinator to prevent accidental data reuse.
    """
    m0,L0,a0,b0 = _prior(prior)
    unique,X,y = _observations(observations,len(m0))
    n = len(unique)
    Sxx,Sxy,Syy = X.T@X,X.T@y,float(y@y)
    Ln = L0+Sxx
    chol = cho_factor(Ln,lower=True,check_finite=True)
    mn = cho_solve(chol,L0@m0+Sxy,check_finite=True)
    an = a0+n/2
    # Equivalent to Syy + m0'L0m0 - mn'Lnmn, avoiding catastrophic cancellation.
    residual = y-X@mn
    displacement = mn-m0
    bn = float(b0 + .5*(residual@residual+displacement@L0@displacement))
    if not np.all(np.isfinite(mn)) or not math.isfinite(bn) or bn <= 0:
        raise FlexorError('invalid_posterior','Posterior arithmetic produced nonfinite or nonpositive scale.','failed')
    logdet0 = float(np.linalg.slogdet(L0)[1])
    logdetn = float(np.linalg.slogdet(Ln)[1])
    log_evidence = (-n*.5*math.log(2*math.pi)+.5*(logdet0-logdetn)
        +a0*math.log(b0)-an*math.log(bn)+float(gammaln(an)-gammaln(a0)))
    if not math.isfinite(log_evidence) or not np.all(np.isfinite(Sxx)) or not np.all(np.isfinite(Sxy)) or not math.isfinite(Syy):
        raise FlexorError('numeric_range_exceeded','Sufficient statistics or evidence exceed float64 range.','unsupported')
    contributions = [{'event_id':o['event_id'],'Sxx':np.outer(x,x).tolist(),'Sxy':(x*yy).tolist(),'Syy':float(yy*yy),'n':1} for o,x,yy in zip(unique,X,y)]
    return {'family':'Normal-Inverse-Gamma','mean':mn.tolist(),'precision':Ln.tolist(),
        'shape':an,'scale':bn,'n':n,'Sxx':Sxx.tolist(),'Sxy':Sxy.tolist(),'Syy':Syy,
        'log_evidence':float(log_evidence),'evidence_ids':[o['event_id'] for o in unique],
        'contributions':contributions,'dtype':'float64','feature_dimension':len(m0),
        'assumptions':['fixed_features','common_parameters','conditionally_independent_normal_errors'],
        'parameterization':'beta|sigma2 ~ N(mean,sigma2*precision^-1); sigma2 ~ InvGamma(shape,scale)'}


def predict(posterior, x, observation=True):
    """Student-t prediction; ``scale_squared`` is distinct from variance."""
    mean,precision,a,b = _prior(posterior)
    features = array(x,'query_features',1)
    if features.shape != mean.shape:
        raise FlexorError('feature_dimension','Query feature dimension differs from the model.')
    leverage = float(features @ cho_solve(cho_factor(precision,lower=True),features))
    scale_squared = (b/a)*((1.0 if observation else 0.0)+leverage)
    if scale_squared < 0 or not math.isfinite(scale_squared):
        raise FlexorError('invalid_predictive_scale','Predictive squared scale is invalid.','failed')
    location, df = float(features@mean),2*a
    if not math.isfinite(location) or not math.isfinite(df):
        raise FlexorError('numeric_range_exceeded','Predictive parameters exceed float64 range.','unsupported')
    scale = math.sqrt(scale_squared)
    interval = [location,location] if scale == 0 else [float(v) for v in t.ppf([.025,.975],df,loc=location,scale=scale)]
    variance = scale_squared*df/(df-2) if df>2 else (0.0 if scale == 0 else None)
    if not np.all(np.isfinite(interval)) or (variance is not None and not math.isfinite(variance)):
        raise FlexorError('numeric_range_exceeded','Predictive interval or variance exceeds float64 range.','unsupported')
    return {'family':'Student-t','df':df,'location':location,'scale_squared':scale_squared,
        'variance':variance,'interval95':interval,'query_kind':'new_observation' if observation else 'latent_mean',
        'uncertainty':'posterior_predictive' if observation else 'parameter_uncertainty',
        'leverage':leverage,'degenerate':scale==0}


def predictive_logpdf(posterior, x, y):
    distribution = predict(posterior,x,True)
    value = float(array(y,'response',0))
    return float(t.logpdf(value,distribution['df'],loc=distribution['location'],scale=math.sqrt(distribution['scale_squared'])))


def prequential(prior, observations):
    """Score each unique event before updating; compare against batch evidence."""
    mean,_,_,_ = _prior(prior)
    unique,_,_ = _observations(observations,len(mean))
    accumulated,scores = [],[]
    current = posterior(prior,[])
    for event in unique:
        score = predictive_logpdf(current,event['x'],event['y'])
        scores.append({'event_id':event['event_id'],'log_score':score,'prediction':predict(current,event['x'])})
        accumulated.append(event)
        current = posterior(prior,accumulated)
    total = math.fsum(s['log_score'] for s in scores)
    return {'scores':scores,'log_score':total,'batch_log_evidence':current['log_evidence'],
        'evidence_gap':total-current['log_evidence'],'posterior':current}
