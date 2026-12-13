"""Deterministic, loss-preserving import of the bounded v0.1 ontology fixtures.

Migration is not evidence admission. Every original record is retained verbatim
in the output's migration envelope; old capability declarations never become
new backend promises. Original files and an existing different target survive.
"""
from __future__ import annotations
from copy import deepcopy
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import uuid
import numpy as np
from jsonschema import Draft202012Validator
from .errors import FlexorError
from .inference import finite
from .representations import moments
from .util import finite_tree

ROOT = Path(__file__).resolve().parents[2]
IMPORTER_VERSION = '1.0.0'


def _json_bytes(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode('utf-8')


def _digest(value):
    return hashlib.sha256(value if isinstance(value,bytes) else _json_bytes(value)).hexdigest()


def _object(properties,required):
    return {'type':'object','additionalProperties':False,'properties':properties,'required':required}


def _tag(kind,properties,required):
    return _object({'kind':{'const':kind},**properties},['kind']+required)


def schema():
    """Separate v1 collection schema, including a discriminated payload union."""
    original=json.loads((ROOT/'references/ontology_v0_1/representation.schema.json').read_text(encoding='utf-8'))
    result=deepcopy(original)
    result['title']='Flexor v1 typed migration/interchange collection'
    result['$id']='urn:flexor:representation:1.0.0'
    result['properties']['schema_version']={'const':'1.0.0'}
    result['required'].append('migration')
    result['properties']['migration']=_object({'importer_version':{'type':'string'},'source_schema_version':{'const':'0.1.0'},'source_digest':{'type':'string'},'source_record_count':{'type':'integer'},'unresolved_references':{'type':'array','items':{'type':'object'}}},['importer_version','source_schema_version','source_digest','source_record_count','unresolved_references'])
    number={'type':'number'}; text={'type':'string'}; nullable_text={'type':['string','null']}
    vector={'type':'array','items':number}; strings={'type':'array','items':text}
    domain={'type':'array','minItems':1,'uniqueItems':True,'items':{'type':['string','number','boolean','null']}}
    roles={'type':'array','minItems':1,'items':_object({'role':text,'ref':text},['role','ref'])}
    scalar={'type':['string','number','boolean','null']}
    payloads=[
        _tag('entity',{'entity_type':text,'identity_namespace':nullable_text,'display_name':nullable_text},['entity_type','identity_namespace','display_name']),
        _tag('variable',{'name':text,'domain':domain,'unit':nullable_text},['name','domain','unit']),
        _tag('finite_factor',{'axes':strings,'domains':{'type':'array','items':domain},'values':{'$ref':'#/$defs/tensor'},'role':{'enum':['distribution','likelihood_model']},'dtype':{'const':'float64'},'shape':{'type':'array','items':{'type':'integer','minimum':1}},'model_version':{'type':'integer','minimum':1},'evidence_id':nullable_text},['axes','domains','values','role','dtype','shape','model_version','evidence_id']),
        _tag('boolean_moments',{'schema_version':{'const':'1.0.0'},'axes':strings,'domains':{'type':'array','items':domain},'coordinate':{'const':'spin_from_domain_index:2*i-1'},'dtype':{'const':'float64'},'moments':{'type':'object','patternProperties':{'^(0|[1-9][0-9]*)$':number},'additionalProperties':False},'radii':{'type':'object','patternProperties':{'^(0|[1-9][0-9]*)$':{'type':'number','minimum':0}},'additionalProperties':False},'anchor':{'type':'object'},'basis_version':text,'max_order':{'type':'integer','minimum':0},'loss':{'type':'object'},'cost':{'type':'object'}},['schema_version','axes','domains','coordinate','dtype','moments','radii','anchor','basis_version','max_order','loss','cost']),
        _tag('raw_expression',{'text':text,'expression_type':text,'content_refs':strings},['text','expression_type','content_refs']),
        _tag('scoped_claim',{'predicate':text,'arguments':{'type':'object','additionalProperties':text},'polarity':{'type':'boolean'},'value':scalar,'unit':nullable_text,'truth_status':text},['predicate','arguments','polarity','value','unit','truth_status']),
        _tag('relation_tuple',{'predicate':text,'arguments':roles,'local_variables':{'type':'object','additionalProperties':domain},'arity':{'type':'integer','minimum':1},'constraint_text':nullable_text,'operational_support':{'const':'declarative'}},['predicate','arguments','local_variables','arity','constraint_text','operational_support']),
        _tag('constraint',{'predicate':text,'arguments':{'type':'object','additionalProperties':text},'condition_text':text,'authority_label':text,'operational_support':{'const':'declarative'}},['predicate','arguments','condition_text','authority_label','operational_support']),
        _tag('valuation',{'agent':text,'target':text,'ordering':{'const':'preferred'},'value':{'type':'null'},'unit':{'type':'null'}},['agent','target','ordering','value','unit']),
        _tag('legacy',{'original':{'type':'object'},'operational_support':{'const':'unavailable'},'reason':text},['original','operational_support','reason'])
    ]
    result['$defs']={'tensor':{'oneOf':[number,{'type':'array','items':{'$ref':'#/$defs/tensor'}}]}}
    record=result['properties']['records']['items']
    record['properties']['payload']={'oneOf':payloads}
    record['properties']['scope']['properties']['valid_time']=_object({'kind':{'const':'opaque_legacy'},'raw':text},['kind','raw'])
    record['properties']['capabilities']['items']['properties']['support']={'const':'declared_legacy'}
    record['properties']['capabilities']['items']['properties']['legacy_support']={'enum':['exact','bounded','approximate','unavailable','declarative']}
    record['properties']['capabilities']['items']['required'].append('legacy_support')
    record['required'] += ['migration','system_recovery']
    record['properties']['migration']=_object({'source_schema_version':{'const':'0.1.0'},'source_record_version':{'type':'integer','minimum':1},'original_record_digest':text,'legacy_record':deepcopy(original['properties']['records']['items']),'mapping':{'enum':['typed','opaque']},'time_parse':{'const':'opaque_preserved'},'operational_admission':{'const':'not_admitted'}},['source_schema_version','source_record_version','original_record_digest','legacy_record','mapping','time_parse','operational_admission'])
    record['properties']['system_recovery']=_object({'routes':{'type':'array','items':_object({'kind':{'const':'migration_original'},'record_id':text,'recovers':{'const':'original_encoded_record_only'}},['kind','record_id','recovers'])}},['routes'])
    Draft202012Validator.check_schema(result)
    return result


def _references(document):
    ids={r['id'] for r in document['records']}
    if len(ids)!=len(document['records']):
        raise FlexorError('duplicate_legacy_id','Original records contain duplicate IDs.')
    edges={e['id'] for e in document['edges']}
    if len(edges)!=len(document['edges']) or ids & edges:
        raise FlexorError('duplicate_legacy_id','Original records/edges contain duplicate IDs.')
    missing=[]
    for r in document['records']:
        refs=[('about',x) for x in r['about']]
        refs += [('provenance.'+key,x) for key in ('sources','derived_from') for x in r['provenance'][key]]
        p=r['payload']
        for key in ('variable','evidence_id','quoted_content','actor','can_execute','prohibited_action','agent','preferred_action'):
            if isinstance(p.get(key),str) and ':' in p[key]:refs.append(('payload.'+key,p[key]))
        refs += [('payload.variables',x) for x in p.get('variables',[]) if isinstance(x,str)]
        for field,ref in refs:
            if ref not in ids: missing.append({'record_id':r['id'],'field':field,'ref':ref,'status':'retained_unresolved'})
    for edge in document['edges']:
        for field,ref in [('arguments',a['ref']) for a in edge['arguments']]+[('evidence',x) for x in edge['evidence']]:
            if ref not in ids:missing.append({'record_id':edge['id'],'field':field,'ref':ref,'status':'retained_unresolved'})
    return missing


def _moment_payload(axes,domains,coefficients,max_order,version):
    count=len(coefficients)
    return {'kind':'boolean_moments','schema_version':'1.0.0','axes':list(axes),'domains':deepcopy(domains),
        'coordinate':'spin_from_domain_index:2*i-1','dtype':'float64','moments':coefficients,'radii':{k:0. for k in coefficients},
        'anchor':{'legacy_record_version':version},'basis_version':'boolean-mask-axis-v1','max_order':max_order,
        'loss':{'recoverability_scope':'payload_only','missing':[m for m in range(2**len(axes)) if str(m) not in coefficients],
            'recovery_route':'explicit_external_factor_resolver_only','recovery_used':False},
        'cost':{'numeric_payload_bytes':16*count,'index_bytes':8*count}}


def _map_payload(record, originals):
    p=record['payload'];kind=p.get('kind');sort=record['sort'];version=record['version']
    if sort=='referent' and isinstance(kind,str):
        return {'kind':'entity','entity_type':kind,'identity_namespace':p.get('identity_namespace'),'display_name':p.get('display_name')}
    if sort=='variable' and {'name','domain','unit'} <= set(p):
        return {'kind':'variable','name':p['name'],'domain':deepcopy(p['domain']),'unit':p['unit']}
    axes=p.get('variables')
    if axes and all(a in originals and originals[a]['sort']=='variable' and isinstance(originals[a]['payload'].get('domain'),list) for a in axes):
        domains=[originals[a]['payload']['domain'] for a in axes]
        if 'probabilities' in p and 'state_order' in p:
            expected=list(itertools.product(*domains))
            actual=[tuple(x) for x in p['state_order']]
            if len(set(actual))!=len(actual) or set(actual)!=set(expected) or len(p['probabilities'])!=len(actual):
                raise FlexorError('legacy_state_order','Legacy joint state table does not enumerate its named domain exactly.')
            by_state=dict(zip(actual,p['probabilities']))
            values=np.asarray([by_state[x] for x in expected],dtype=float).reshape(tuple(map(len,domains)))
            return {'kind':'finite_factor','axes':list(axes),'domains':deepcopy(domains),'values':values.tolist(),'role':'distribution','dtype':'float64','shape':list(values.shape),'model_version':version,'evidence_id':None}
        if all(d==[0,1] for d in domains) and p.get('characters')==['1','s_A','s_B','s_A*s_B'] and len(axes)==2 and len(p.get('coefficients',[]))==4:
            return _moment_payload(axes,domains,{str(i):float(v) for i,v in enumerate(p['coefficients'])},2,version)
        if all(d==[0,1] for d in domains) and isinstance(p.get('p_one'),list) and len(p['p_one'])==len(axes):
            if any(not 0<=x<=1 for x in p['p_one']):raise FlexorError('legacy_probability','Legacy marginal is outside [0,1].')
            coeff={'0':1.};coeff.update({str(1<<i):float(2*x-1) for i,x in enumerate(p['p_one'])})
            return _moment_payload(axes,domains,coeff,1,version)
    if kind=='likelihood' and p.get('variable') in originals and originals[p['variable']]['sort']=='variable':
        domain=originals[p['variable']]['payload'].get('domain')
        if domain:
            return {'kind':'finite_factor','axes':[p['variable']],'domains':[deepcopy(domain)],'values':deepcopy(p['weights']),'role':'likelihood_model','dtype':'float64','shape':[len(domain)],'model_version':version,'evidence_id':p.get('evidence_id')}
    if 'text' in p and isinstance(p['text'],str):
        return {'kind':'raw_expression','text':p['text'],'expression_type':kind or 'legacy_expression','content_refs':[p['quoted_content']] if p.get('quoted_content') else []}
    if kind in ('measurement_record','measurement_estimate','color_report') and 'value' in p:
        return {'kind':'scoped_claim','predicate':p.get('quantity',kind),'arguments':{f'about_{i}':v for i,v in enumerate(record['about'])},'polarity':True,'value':p['value'],'unit':p.get('unit'),'truth_status':record['epistemic_status']}
    if kind=='n_ary_relation' and {'predicate','local_variables','arguments','arity'} <= set(p):
        return {'kind':'relation_tuple','predicate':p['predicate'],'arguments':[{'role':a['role'],'ref':a['variable']} for a in p['arguments']],
            'local_variables':deepcopy(p['local_variables']),'arity':p['arity'],'constraint_text':p.get('constraint'),'operational_support':'declarative'}
    if kind=='norm' and {'prohibited_action','condition','authority_label'} <= set(p):
        return {'kind':'constraint','predicate':'prohibits','arguments':{'action':p['prohibited_action']},'condition_text':p['condition'],'authority_label':p['authority_label'],'operational_support':'declarative'}
    if kind=='preference' and {'agent','preferred_action'} <= set(p):
        return {'kind':'valuation','agent':p['agent'],'target':p['preferred_action'],'ordering':'preferred','value':None,'unit':None}
    return {'kind':'legacy','original':deepcopy(p),'operational_support':'unavailable','reason':'No complete recognized v1 operational interpretation; original encoded payload retained.'}


def validate_collection(document):
    """Schema + cross-record/numerical semantics; unresolved lineage is retained."""
    finite_tree(document)
    Draft202012Validator(schema()).validate(document)
    ids={r['id'] for r in document['records']}
    indexed={r['id']:r for r in document['records']}
    if len(ids)!=len(document['records']):raise FlexorError('duplicate_record_id','Record IDs must be unique.')
    sort_sets={'entity':{'referent'},'variable':{'variable'},'finite_factor':{'distribution','model'},'boolean_moments':{'distribution'},'raw_expression':{'expression'},'scoped_claim':{'expression'},'relation_tuple':{'relation'},'constraint':{'constraint'},'valuation':{'valuation'}}
    for record in document['records']:
        p=record['payload'];kind=p['kind']
        if kind in sort_sets and record['sort'] not in sort_sets[kind]:raise FlexorError('payload_sort_mismatch','Typed payload conflicts with the original content sort.')
        if record['id']!=record['migration']['legacy_record']['id'] or record['version']!=record['migration']['source_record_version']:
            raise FlexorError('legacy_identity_changed','Migration must preserve source IDs and record versions.')
        if kind in ('finite_factor','boolean_moments'):
            for axis,domain in zip(p['axes'],p['domains']):
                if axis not in indexed or indexed[axis]['payload']['kind']!='variable' or indexed[axis]['payload']['domain']!=domain:
                    raise FlexorError('legacy_axis_domains','Numeric axes must match their declared variable domains.')
        if kind=='finite_factor':
            role='distribution' if p['role']=='distribution' else 'potential'
            vars=[{'id':a,'domain':d} for a,d in zip(p['axes'],p['domains'])]
            if len(p['axes'])!=len(p['domains']):raise FlexorError('legacy_axis_domains','Axis/domain counts differ.')
            # Validate likelihood as a potential without turning it into admitted evidence.
            finite.infer(vars,[{'id':record['id'],'axes':p['axes'],'domains':p['domains'],'values':p['values'],'role':role}])
            if list(np.asarray(p['values']).shape)!=p['shape']:raise FlexorError('legacy_shape','Recorded shape differs from numeric payload.')
        elif kind=='boolean_moments':
            if len(p['moments'])==2**len(p['axes']):moments.decode(p)
            else:moments.query(p,[],{})
        elif kind=='relation_tuple':
            if p['arity']!=len(p['arguments']) or len({a['role'] for a in p['arguments']})!=p['arity']:
                raise FlexorError('legacy_relation_arity','N-ary role count or uniqueness was not preserved.')
            if any(a['ref'] not in p['local_variables'] for a in p['arguments']):raise FlexorError('legacy_local_reference','Relation argument points to absent local variable.')
        elif kind=='variable':
            vals=[json.dumps(v,sort_keys=True,allow_nan=False) for v in p['domain']]
            if len(set(vals))!=len(vals):raise FlexorError('legacy_domain','Variable contains duplicate states.')
    return {'status':'valid','records':len(document['records']),'edges':len(document['edges'])}


def _publish_new(path,data):
    path=Path(path)
    if path.exists():
        if path.read_bytes()==data:return
        raise FlexorError('output_exists','Migration refuses to overwrite a different previous output.')
    path.parent.mkdir(parents=True,exist_ok=True)
    staging=path.with_name('.'+path.name+'.staged-'+uuid.uuid4().hex)
    with staging.open('xb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    # Hard-link publication is atomic and cannot overwrite a concurrent writer.
    # Staging file remains preserved; there are no destructive cleanup operations.
    try:os.link(staging,path)
    except FileExistsError as exc:raise FlexorError('output_exists','Another writer published this target.') from exc


def migrate(input_path, output_path, report_path, from_version='0.1.0', to_version='1.0.0'):
    if (from_version,to_version)!=('0.1.0','1.0.0'):
        raise FlexorError('unsupported_migration','Only explicit 0.1.0 → 1.0.0 migration is registered.','unsupported')
    source=Path(input_path);output=Path(output_path);report=Path(report_path)
    if source.resolve() in (output.resolve(),report.resolve()) or output.resolve()==report.resolve():
        raise FlexorError('unsafe_migration_destination','Source, target and receipt must be distinct files.')
    source_bytes=source.read_bytes()
    def invalid_constant(value):raise FlexorError('nonfinite','Nonfinite JSON number in legacy source.')
    original=json.loads(source_bytes,parse_constant=invalid_constant)
    old_schema=json.loads((ROOT/'references/ontology_v0_1/representation.schema.json').read_text())
    Draft202012Validator(old_schema).validate(original)
    missing=_references(original)
    indexed={r['id']:r for r in original['records']}
    converted=[];mappings=[]
    for old in original['records']:
        record=deepcopy(old);payload=_map_payload(old,indexed)
        record['payload']=payload
        record['scope']['valid_time']={'kind':'opaque_legacy','raw':old['scope']['valid_time']}
        record['capabilities']=[dict(c,support='declared_legacy',legacy_support=c['support']) for c in old['capabilities']]
        mapping='opaque' if payload['kind']=='legacy' else 'typed'
        record['migration']={'source_schema_version':'0.1.0','source_record_version':old['version'],'original_record_digest':_digest(old),
            'legacy_record':deepcopy(old),'mapping':mapping,'time_parse':'opaque_preserved','operational_admission':'not_admitted'}
        record['system_recovery']={'routes':[{'kind':'migration_original','record_id':old['id'],'recovers':'original_encoded_record_only'}]}
        converted.append(record)
        mappings.append({'old_id':old['id'],'old_version':old['version'],'new_id':record['id'],'new_version':record['version'],'payload_kind':payload['kind'],'mapping':mapping,'valid_time':record['scope']['valid_time'],'operational_admission':'not_admitted'})
    target={'schema_version':'1.0.0','records':converted,'edges':deepcopy(original['edges']),
        'migration':{'importer_version':IMPORTER_VERSION,'source_schema_version':'0.1.0','source_digest':_digest(source_bytes),'source_record_count':len(original['records']),'unresolved_references':missing}}
    validate_collection(target)
    target_bytes=_json_bytes(target)
    typed=sum(r['migration']['mapping']=='typed' for r in converted)
    pairs=list(zip(original['records'],converted))
    preservation={
        'ids':all(a['id']==b['id'] for a,b in pairs),
        'record_versions':all(a['version']==b['version'] for a,b in pairs),
        'mode_scope_provenance':all(all(a[k]==b[k] for k in ('sort','level','mode','provenance','epistemic_status','uncertainty')) and all(a['scope'][k]==b['scope'][k] for k in ('world','perspective','recorded_time')) for a,b in pairs),
        'opaque_time_preserved':all(b['scope']['valid_time']=={'kind':'opaque_legacy','raw':a['scope']['valid_time']} for a,b in pairs),
        'payload_only_loss_unchanged':all(a['loss']==b['loss'] and b['loss']['recoverability_scope']=='payload_only' for a,b in pairs),
        'edge_roles_and_arity':target['edges']==original['edges'],
        'full_original_records_retained':all(b['migration']['legacy_record']==a for a,b in pairs),
        'legacy_capabilities_not_promoted':all(all(c['support']=='declared_legacy' for c in b['capabilities']) for b in converted),
    }
    if not all(preservation.values()):raise FlexorError('migration_preservation_failed','An original meaning/identity field changed.','failed')
    receipt={'status':'exact','operation':'migrate','source_schema_version':'0.1.0','target_schema_version':'1.0.0','importer_version':IMPORTER_VERSION,
        'importer_code_sha256':_digest(Path(__file__).read_bytes()),'source_sha256':_digest(source_bytes),'target_sha256':_digest(target_bytes),
        'source_schema_sha256':_digest(old_schema),'target_schema_sha256':_digest(schema()),
        'output_path':str(output),'report_path':str(report),'source_records':len(converted),'migrated_records':typed,'opaque_records':len(converted)-typed,'rejected_records':0,
        'edges_preserved':len(original['edges']),'mappings':mappings,'unresolved_references':missing,
        'preservation_checks':preservation,
        'limitations':['Migration validates the representation; it does not activate legacy records as observations or establish the truth of old claims.','All legacy valid-time strings remain opaque; no timestamps are invented.','Unknown payloads retain original bytes-as-JSON under an explicit unavailable wrapper.']}
    receipt_bytes=_json_bytes(receipt)
    for path,data in ((output,target_bytes),(report,receipt_bytes)):
        if path.exists() and path.read_bytes()!=data:raise FlexorError('output_exists','Migration refuses to replace an earlier output; choose fresh destinations.')
    _publish_new(output,target_bytes);_publish_new(report,receipt_bytes)
    # Verify actual files, not only successful write calls.
    if _digest(output.read_bytes())!=receipt['target_sha256'] or source.read_bytes()!=source_bytes:
        raise FlexorError('migration_readback_failed','Migration file verification failed.','failed')
    return receipt
