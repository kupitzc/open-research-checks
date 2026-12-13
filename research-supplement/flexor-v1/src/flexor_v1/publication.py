"""Publication-time validation of actual typed records and numerical derivations.

This gate runs before numeric blobs or authoritative SQLite rows are published.
It validates payloads, not merely the presence of capability labels. Bounded
recomputation deliberately spends CPU to verify v1's small numerical views.
"""
from __future__ import annotations
from typing import Literal
from datetime import datetime
import math
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter, ValidationError
from .errors import FlexorError
from .ir import OperationType, Scope, Sort, Mode
from .util import finite_tree, digest
from .units import convert, unit_info
from .inference import finite,learning,temporal
from .inference._validation import array, symmetric, integer
from .representations import moments,response

KINDS = ('entity','variable','factor','finite_observation','gaussian_model','gaussian_observation','regression_model','regression_observation','mechanism_instance','claim','relation','constraint','valuation','expression','belief_component','gaussian_state','parameter_posterior','forecast','boolean_moments','response_cache','diffusion_view')
SOURCE_KINDS=set(KINDS[:14])
SORTS={'entity':'referent','variable':'variable','factor':'model','finite_observation':'process','gaussian_model':'model','gaussian_observation':'process','regression_model':'model','regression_observation':'process','mechanism_instance':'model','claim':'expression','relation':'relation','constraint':'constraint','valuation':'valuation','expression':'expression','belief_component':'distribution','gaussian_state':'distribution','parameter_posterior':'distribution','forecast':'distribution','boolean_moments':'distribution','response_cache':'model','diffusion_view':'model'}


class Payload(BaseModel):
    model_config=ConfigDict(extra='allow',allow_inf_nan=False)


class FinitePayload(Payload):
    axes:list[str]=Field(min_length=1)
    domains:list[list[JsonValue]]=Field(min_length=1)
    probabilities:list[JsonValue]
    log_normalizer:float
    state_count:int=Field(ge=1)
    factor_ids:list[str]=Field(min_length=1)
    dtype:Literal['float64']
    shape:list[int]


class GaussianPayload(Payload):
    mean:list[float]=Field(min_length=1)
    cov:list[list[float]]
    time:int
    model:str
    unit:str
    evidence_ids:list[str]
    trace:list[dict[str,JsonValue]]
    dtype:Literal['float64']


class ParameterPayload(Payload):
    family:Literal['Normal-Inverse-Gamma']
    model:str
    mean:list[float]=Field(min_length=1)
    precision:list[list[float]]
    shape:float=Field(gt=0)
    scale:float=Field(gt=0)
    n:int=Field(ge=0)
    Sxx:list[list[float]]
    Sxy:list[float]
    Syy:float=Field(ge=0)
    log_evidence:float
    evidence_ids:list[str]
    contributions:list[dict[str,JsonValue]]
    dtype:Literal['float64']


class MomentPayload(Payload):
    kind:Literal['boolean_moments']
    schema_version:Literal['1.0.0']
    axes:list[str]=Field(min_length=1)
    domains:list[list[JsonValue]]
    moments:dict[str,float]
    radii:dict[str,float]
    coordinate:Literal['spin_from_domain_index:2*i-1']
    basis_version:Literal['boolean-mask-axis-v1']
    max_order:int=Field(ge=0)
    anchor:dict[str,JsonValue]
    loss:dict[str,JsonValue]
    dtype:Literal['float64']


class ResponsePayload(Payload):
    kind:Literal['response_cache']
    schema_version:Literal['1.0.0']
    axes:list[str]=Field(min_length=1)
    domains:list[list[JsonValue]]
    coordinates:Literal['binary','spin']
    baseline:list[float]
    jacobian:list[list[float]]
    hessian:list[JsonValue]|None
    anchor:dict[str,JsonValue]
    basis_version:Literal['domain-index-features-v1']
    feature_widths:list[float]
    readout_widths:list[float]
    validity:dict[str,JsonValue]
    dtype:Literal['float64']


class TemporalResponsePayload(Payload):
    anchor_digest:str
    model_digest:str
    coordinate:Literal['last_observation_value']
    gain:list[list[float]]|None
    validity:Literal['same model, event ordering and observation time only']


class GaussianForecast(Payload):
    mean:list[float]
    cov:list[list[float]]
    time:int
    unit:str
    query_kind:Literal['latent_state','measured_reading']
    new_evidence:Literal[False]


class ForecastPayload(Payload):
    latent:GaussianForecast
    observation:GaussianForecast
    model:str
    unit:str


class DiffusionPayload(Payload):
    kind:Literal['diffusion_view']
    schema_version:Literal['1.0.0']
    node_ids:list[str]=Field(min_length=1,max_length=256)
    adjacency:list[list[float]]
    effective_adjacency:list[list[float]]
    degrees:list[float]
    T:list[list[float]]
    levels:list[dict[str,JsonValue]]=Field(min_length=1,max_length=10)
    final_basis:list[list[float]]
    final_operator:list[list[float]]
    graph_version:int|str
    graph_digest:str
    basis_version:str
    dtype:Literal['float64']
    ranks:list[int]
    loss:dict[str,JsonValue]


class Provenance(BaseModel):
    model_config=ConfigDict(extra='forbid')
    sources:list[str]
    derived_from:list[str]
    assumptions:list[str]


class RuntimeRecord(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    id:str=Field(min_length=1)
    schema_version:Literal['1.0.0']
    kind:Literal[KINDS]
    sort:Sort
    level:Literal['L0','L1','L2','L3','L4']
    substrate:Literal['raw','symbolic','graph','probabilistic','spectral','program','latent','hybrid']
    mode:Mode
    label:str
    scope:Scope
    payload:dict[str,JsonValue]
    about:list[str]
    epistemic_status:Literal['recorded','stipulated','derived','unresolved']
    capabilities:list[dict[str,JsonValue]]
    provenance:Provenance
    uncertainty:dict[str,JsonValue]
    loss:dict[str,JsonValue]
    digest:str=Field(pattern='^[0-9a-f]{64}$')
    version:int=Field(ge=1)


def _require(condition,code,message):
    if not condition:raise FlexorError(code,message)


def _equal(actual,expected,name):
    a,b=array(actual,name),array(expected,name+'.expected')
    _require(a.shape==b.shape and np.allclose(a,b,rtol=1e-10,atol=1e-12),'derived_value_mismatch',f'{name} differs from its declared computation.')


def _record(records,ref,kind=None):
    _require(ref in records,'missing_derivation_parent',f'Absent referenced record {ref}.')
    r=records[ref]
    if kind:_require(r['kind']==kind,'wrong_derivation_parent',f'{ref} has wrong type for this computation.')
    return r['payload']


def _model_observations(records,model_id,ids,kind):
    model=records[model_id]['payload'];out=[]
    _require(len(set(ids))==len(ids),'duplicate_evidence_id','A derived payload repeats an observation.')
    for oid in ids:
        op=_record(records,oid,kind)
        _require(op['model']==model_id,'wrong_observation_model','Derived evidence belongs to a different model.')
        if kind=='gaussian_observation':
            out.append({'event_id':oid,'time':op['time'],'value':[convert(v,op['unit'],model['unit']) for v in op['value']]})
        else:
            _require(len(op['x'])==len(op['x_units'])==len(model['feature_units']),'feature_dimension','Declared feature dimensions differ.')
            out.append({'event_id':oid,'x':[convert(v,u,t) for v,u,t in zip(op['x'],op['x_units'],model['feature_units'])],'y':convert(op['y'],op['y_unit'],model['y_unit'])})
    return out


def _finite_factors(records,payload):
    result=[]
    for fid in payload['factor_ids']:
        factor=_record(records,fid)
        if factor['kind']=='factor':
            _require(factor['role']!='likelihood_model','unadmitted_likelihood','An observation-model definition is not an admitted observation.')
            result.append({'id':fid,'axes':factor['axes'],'values':factor['values'],'domains':factor.get('domains'),'role':factor['role']})
        elif factor['kind']=='finite_observation':
            source=_record(records,factor['model'],'factor') if factor.get('model') else factor
            result.append({'id':fid,'axes':source['axes'],'values':source['values'],'role':'likelihood'})
        else:raise FlexorError('wrong_derivation_parent','Finite belief depends on a non-factor record.')
    return result


def _anchor_component(record,records,payload):
    candidates=[records[r]['payload'] for r in record['provenance']['derived_from'] if r in records and records[r]['kind']=='belief_component' and records[r]['payload']['axes']==payload['axes']]
    _require(len(candidates)==1,'view_read_alignment','Numeric view needs one matching belief parent.')
    comp=candidates[0]
    _require(payload['anchor'].get('belief_digest')==digest(comp),'view_anchor_mismatch','View anchor differs from its parent belief.')
    _require(payload['domains']==comp['domains'],'domain_order_mismatch','View domains differ from its parent belief.')
    return comp


def validate_diffusion(payload):
    DiffusionPayload.model_validate(payload)
    ids=payload['node_ids'];n=len(ids)
    _require(len(set(ids))==n,'invalid_node_order','Diffusion node IDs must be unique.')
    w=array(payload['adjacency'],'diffusion.adjacency',2)
    _require(w.shape==(n,n) and np.allclose(w,w.T,rtol=0,atol=1e-12),'invalid_affinity','Diffusion adjacency must be square and symmetric.')
    _require(np.min(w)>=0,'negative_affinity','Diffusion adjacency must be nonnegative.')
    # Adjacency may have negative eigenvalues; it is symmetric, not necessarily PSD.
    effective=w.copy();isolates=np.flatnonzero(effective.sum(axis=1)==0);effective[isolates,isolates]=1.
    degrees=effective.sum(axis=1);t=(np.eye(n)+effective/np.sqrt(degrees[:,None]*degrees[None,:]))/2
    _equal(payload['effective_adjacency'],effective,'effective adjacency');_equal(payload['degrees'],degrees,'degrees');_equal(payload['T'],t,'lazy diffusion operator')
    _require(payload['graph_digest']==digest({'node_ids':ids,'adjacency':w.tolist(),'graph_version':payload['graph_version']}),'graph_digest_mismatch','Diffusion graph digest differs from its coordinates.')
    b,c=np.eye(n),t
    ranks=[n]
    for j,level in enumerate(payload['levels']):
        q,r=array(level['Q'],'Q',2),array(level['R'],'R',2)
        rank=q.shape[1]
        _require(q.shape[0]==c.shape[0] and r.shape==(c.shape[0],c.shape[0]-rank),'diffusion_shape','Hierarchy retained/detail ranks are inconsistent.')
        _equal(q.T@q,np.eye(rank),'retained orthogonality');_equal(r.T@r,np.eye(r.shape[1]),'detail orthogonality');_equal(q@q.T+r@r.T,np.eye(c.shape[0]),'range completeness')
        next_b=b@q;next_c=q.T@(c@c)@q;detail=b@r
        _equal(level['B'],next_b,'lifting recurrence');_equal(level['C'],next_c,'dyadic operator recurrence');_equal(level['D'],detail,'detail lifting')
        _require(level['operator_power']==2**(j+1),'operator_power_mismatch','Stored diffusion power is wrong.')
        _require(level['input_rank']==c.shape[0] and level['rank']==rank and level['detail_rank']==r.shape[1],'diffusion_rank_mismatch','Stored ranks differ from basis dimensions.')
        range_residual=np.linalg.norm(c-q@q.T@c,ord='fro')
        operator_residual=np.linalg.norm(np.linalg.matrix_power(t,2**(j+1))-next_b@next_c@next_b.T,ord='fro')
        _equal(level['range_residual_fro'],range_residual,'range residual');_equal(level['operator_residual_fro'],operator_residual,'operator residual')
        b,c=next_b,next_c;ranks.append(rank)
    _equal(payload['final_basis'],b,'final basis');_equal(payload['final_operator'],c,'final operator')
    _require(payload['ranks']==ranks,'diffusion_rank_mismatch','Hierarchy rank sequence is inconsistent.')
    _require(payload['loss'].get('truth_semantics')=='none_routing_only','diffusion_truth_claim','Diffusion cannot establish factual probability.')


def validate_snapshot(candidate):
    """Raise FlexorError before publication if any runtime contract is violated."""
    try:
        finite_tree(candidate)
        records=candidate['records'];world=candidate['world']
        active=candidate['active_events']
        _require(len(active)==len(set(active)),'duplicate_active_event','A snapshot cannot admit one event twice.')
        _require(isinstance(records,dict),'invalid_snapshot','Records must be an ID-indexed mapping.')
        for rid,record in records.items():
            RuntimeRecord.model_validate(record)
            p=record['payload'];kind=record['kind']
            _require(record['id']==rid,'record_identity_mismatch','Mapping key differs from record ID.')
            _require(record['scope']['world']==world,'record_world_mismatch','Record crossed a world namespace.')
            _require(set(record['provenance']['sources']).issubset(active),'inactive_record_support','Published state cannot depend on an inactive source.')
            expected_sort='distribution' if kind=='factor' and p.get('role')=='distribution' else SORTS[kind]
            _require(record['sort']==expected_sort,'payload_sort_mismatch','Record sort disagrees with payload variant.')
            timestamp=record['scope'].get('recorded_time')
            _require(isinstance(timestamp,str) and bool(timestamp),'missing_recorded_time','Runtime records need an explicit recording timestamp.')
            datetime.fromisoformat(timestamp.replace('Z','+00:00'))
            _require(record['loss'].get('recoverability_scope')=='payload_only','loss_scope_changed','Payload loss scope must remain explicit.')
            if kind in SOURCE_KINDS:
                _require(p.get('kind')==kind,'payload_kind_mismatch','Record and source payload discriminants differ.')
                if kind=='expression' and p.get('copied_from'):
                    _require(isinstance(p.get('text'),str) and isinstance(p.get('support_active'),bool),'invalid_copied_report','Copied report lacks text/support status.')
                else:
                    TypeAdapter(OperationType).validate_python(p)
                    _require(p['id']==rid and p['mode']==record['mode'],'source_envelope_mismatch','Source payload identity or modality differs from envelope.')
                if kind in {'finite_observation','gaussian_observation','regression_observation'}:
                    _require(record['mode']=='observation','modality_not_evidence','Only an admitted observation can supply a numerical likelihood.')
                if kind in {'variable','factor','gaussian_model','regression_model','mechanism_instance'}:
                    _require(record['mode']=='definition','model_not_stipulated','Executable models require explicit stipulated definitions.')
                expected_model={'gaussian_observation':'gaussian_model','regression_observation':'regression_model','finite_observation':'factor','mechanism_instance':'regression_model'}.get(kind)
                if expected_model and p.get('model'):_record(records,p['model'],expected_model)
                if kind=='relation' and p['predicate']=='causes':
                    _require(bool(p.get('causal_model')),'causal_model_required','A causal relation requires an explicitly causal model.')
                    causal_model=_record(records,p['causal_model'],'factor')
                    _require(causal_model.get('causal') is True,'causal_model_required','A correlation model cannot license a causal relation.')
                if kind=='gaussian_model':temporal.validate_model(p)
                elif kind=='regression_model':
                    learning._prior(p['prior'])
                    _require(len(p['features'])==len(p['feature_units'])==len(p['prior']['mean']),'feature_dimension','Regressor features/units/prior disagree.')
                elif kind=='factor':
                    domains=[_record(records,a,'variable')['domain'] for a in p['axes']]
                    values=array(p['values'],'factor values')
                    _require(values.shape==tuple(map(len,domains)) and np.min(values)>=0,'factor_shape','Factor axes/shape/nonnegativity failed.')
                    if p['role']=='distribution':_equal(values.sum(),1.,'factor normalization')
                    if p.get('domains') is not None:_require(p['domains']==domains,'domain_order_mismatch','Factor domain order changed.')
            elif kind=='belief_component':
                FinitePayload.model_validate(p);finite._component(p)
                domains=[_record(records,a,'variable')['domain'] for a in p['axes']]
                _require(p['domains']==domains,'domain_order_mismatch','Belief domains differ from variable domains.')
                _require(p['shape']==list(map(len,domains)) and p['state_count']==math.prod(map(len,domains)),'belief_shape','Belief state count/shape mismatch.')
                checked=finite.infer([{'id':a,'domain':d} for a,d in zip(p['axes'],domains)],_finite_factors(records,p),max_states=max(4096,p['state_count']))
                _require(len(checked['components'])==1,'belief_component_split','Published component has disconnected factors.')
                actual=checked['components'][0]
                _equal(p['probabilities'],actual['probabilities'],'belief probabilities');_equal(p['log_normalizer'],actual['log_normalizer'],'belief normalizer')
            elif kind=='gaussian_state':
                GaussianPayload.model_validate(p)
                model=_record(records,p['model'],'gaussian_model');symmetric(p['cov'],'Gaussian state covariance',len(p['mean']))
                check=temporal.replay(model,_model_observations(records,p['model'],p['evidence_ids'],'gaussian_observation'))
                _equal(p['mean'],check['mean'],'Gaussian mean');_equal(p['cov'],check['cov'],'Gaussian covariance')
                _require(p['time']==check['time'],'state_time_mismatch','Filtered state time differs from its replayed evidence.')
                _require(p['unit']==model['unit'],'state_unit_mismatch','Filtered state unit differs from model.')
            elif kind=='parameter_posterior':
                ParameterPayload.model_validate(p);learning._prior(p)
                model=_record(records,p['model'],'regression_model')
                check=learning.posterior(model['prior'],_model_observations(records,p['model'],p['evidence_ids'],'regression_observation'))
                for key in ('mean','precision','shape','scale','n','Sxx','Sxy','Syy','log_evidence'):_equal(p[key],check[key],'parameter '+key)
                _require(p['contributions']==check['contributions'],'source_statistics_mismatch','Source contributions differ from retained observations.')
            elif kind=='forecast':
                ForecastPayload.model_validate(p);model=_record(records,p['model'],'gaussian_model')
                state_candidates=[records[r]['payload'] for r in record['provenance']['derived_from'] if r in records and records[r]['kind']=='gaussian_state' and records[r]['payload']['model']==p['model']]
                _require(len(state_candidates)==1,'forecast_parent','Forecast needs exactly one filtered state parent.')
                for key,observed in (('latent',False),('observation',True)):
                    expected=temporal.forecast(state_candidates[0],model,1,observed)
                    for quantity in ('mean','cov','time'):_equal(p[key][quantity],expected[quantity],'forecast '+key+' '+quantity)
            elif kind=='boolean_moments':
                MomentPayload.model_validate(p);moments._validate(p)
                comp=_anchor_component(record,records,p);expected=moments.encode(comp,anchor=p['anchor'])
                _require(p['max_order']<=len(p['axes']),'moment_order','Moment order exceeds variable count.')
                for key,value in p['moments'].items():
                    _require(abs(value-expected['moments'][key])<=p['radii'].get(key,0.)+1e-12,'invalid_moment_values','Retained moment does not enclose its declared anchor.')
                missing=[m for m in range(2**len(p['axes'])) if str(m) not in p['moments']]
                _require(p['loss'].get('missing')==missing,'moment_loss_mismatch','Missing interaction contract disagrees with payload.')
            elif kind=='response_cache':
                if p.get('coordinate')=='last_observation_value':
                    TemporalResponsePayload.model_validate(p)
                    states=[records[r]['payload'] for r in record['provenance']['derived_from'] if r in records and records[r]['kind']=='gaussian_state']
                    _require(len(states)==1,'response_parent','Temporal response needs one filtered-state parent.')
                    state=states[0];model=_record(records,state['model'],'gaussian_model')
                    raw_state={k:v for k,v in state.items() if k!='model'}
                    _require(p['anchor_digest']==digest(raw_state) and p['model_digest']==digest(model),'response_anchor_mismatch','Temporal response anchor/model changed.')
                    gain=next((row.get('gain') for row in reversed(state['trace']) if row.get('gain') is not None),None)
                    if gain is None:_require(p['gain'] is None,'response_gain','No observed update can supply a Kalman gain.')
                    else:_equal(p['gain'],gain,'temporal response gain')
                else:
                    ResponsePayload.model_validate(p);response._validate(p)
                    comp=_anchor_component(record,records,p);expected=response.build(comp,anchor=p['anchor'],coordinates=p['coordinates'],second=p['hessian'] is not None)
                    for key in ('baseline','jacobian'):_equal(p[key],expected[key],'response '+key)
                    if p['hessian'] is not None:_equal(p['hessian'],expected['hessian'],'response second derivative')
                    _require(p['validity']==expected['validity'],'response_remainder_contract','Response validity bound disagrees with the kernel.')
            elif kind=='diffusion_view':validate_diffusion(p)
        hierarchy=candidate.get('routing',{}).get('hierarchy')
        if hierarchy is not None:validate_diffusion(hierarchy)
        for rid,record in records.items():
            kind=record['kind']
            if kind in {'finite_observation','gaussian_observation','regression_observation'}:
                target_kind={'finite_observation':'belief_component','gaussian_observation':'gaussian_state','regression_observation':'parameter_posterior'}[kind]
                field='factor_ids' if kind=='finite_observation' else 'evidence_ids'
                uses=sum(rid in r['payload'].get(field,[]) for r in records.values() if r['kind']==target_kind)
                _require(uses==1,'unassimilated_or_repeated_observation','Every admitted observation must enter exactly one compatible numerical state.')
        return {'status':'valid','record_count':len(records),'validation':'typed_payloads_and_bounded_derivation_recomputation'}
    except FlexorError:raise
    except (ValidationError,ValueError,TypeError,KeyError,IndexError) as exc:
        raise FlexorError('publication_contract',str(exc)) from exc


def runtime_schema():
    """Wire schema for envelopes and tagged payload minima; semantics run in Python."""
    result=RuntimeRecord.model_json_schema()
    result['title']='Flexor v1 runtime record publication contract'
    result['description']='Discriminated payload minima; numerical/source semantics are additionally enforced by validate_snapshot before publication.'
    source_schema=TypeAdapter(OperationType).json_schema()
    definitions=result.setdefault('$defs',{})
    definitions.update(source_schema.pop('$defs',{}))
    copied={'type':'object','required':['kind','text','copied_from','support_active'],'properties':{'kind':{'const':'expression'},'text':{'type':'string'},'copied_from':{'type':'string'},'support_active':{'type':'boolean'}},'additionalProperties':True}
    rules=[]
    mapping=source_schema['discriminator']['mapping']
    for kind in sorted(SOURCE_KINDS):
        payload={'$ref':mapping[kind]}
        if kind=='expression':payload={'anyOf':[payload,copied]}
        rules.append({'if':{'properties':{'kind':{'const':kind}}},'then':{'properties':{'payload':payload}}})
    variants={'belief_component':FinitePayload,'gaussian_state':GaussianPayload,'parameter_posterior':ParameterPayload,'forecast':ForecastPayload,'boolean_moments':MomentPayload,'diffusion_view':DiffusionPayload}
    for kind,model in variants.items():
        item=model.model_json_schema();definitions.update(item.pop('$defs',{}))
        rules.append({'if':{'properties':{'kind':{'const':kind}}},'then':{'properties':{'payload':item}}})
    items=[]
    for model in (ResponsePayload,TemporalResponsePayload):
        item=model.model_json_schema();definitions.update(item.pop('$defs',{}));items.append(item)
    rules.append({'if':{'properties':{'kind':{'const':'response_cache'}}},'then':{'properties':{'payload':{'oneOf':items}}}})
    result['allOf']=rules
    return result
