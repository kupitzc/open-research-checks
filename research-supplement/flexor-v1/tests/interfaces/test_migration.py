"""Migration preserves meaning and refusal conditions, not merely schema labels."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import pytest
from jsonschema import ValidationError
from flexor_v1.errors import FlexorError
from flexor_v1.migration import migrate,validate_collection,schema
from flexor_v1.inference import finite
from flexor_v1.representations import moments

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'references/ontology_v0_1/examples.json'


def test_migration_preserves_original_and_all_envelopes(tmp_path):
    before=SOURCE.read_bytes();old=json.loads(before)
    receipt=migrate(SOURCE,tmp_path/'v1.json',tmp_path/'receipt.json')
    result=json.loads((tmp_path/'v1.json').read_text())
    assert receipt['source_records']==29
    assert receipt['migrated_records']+receipt['opaque_records']==29
    assert receipt['opaque_records']>0 and receipt['migrated_records']>0
    assert result['edges']==old['edges']
    assert SOURCE.read_bytes()==before
    assert receipt['target_sha256']==hashlib.sha256((tmp_path/'v1.json').read_bytes()).hexdigest()
    assert validate_collection(result)['status']=='valid'
    for previous,new in zip(old['records'],result['records']):
        assert new['id']==previous['id'] and new['version']==previous['version']
        assert new['migration']['legacy_record']==previous
        for key in ['sort','level','substrate','mode','about','provenance','epistemic_status','uncertainty','loss']:
            assert new[key]==previous[key]
        assert new['scope']['valid_time']=={'kind':'opaque_legacy','raw':previous['scope']['valid_time']}
        assert new['scope']['recorded_time']==previous['scope']['recorded_time']
        assert new['loss']['recoverability_scope']=='payload_only'
        assert new['migration']['operational_admission']=='not_admitted'
        assert all(c['support']=='declared_legacy' for c in new['capabilities'])
    assert receipt['unresolved_references']==[]


def test_migration_numeric_payloads_are_usable_and_not_invented(tmp_path):
    migrate(SOURCE,tmp_path/'v1.json',tmp_path/'receipt.json')
    records={r['id']:r for r in json.loads((tmp_path/'v1.json').read_text())['records']}
    joint=records['model:positive']['payload']
    result=finite.infer([{'id':a,'domain':d} for a,d in zip(joint['axes'],joint['domains'])],[dict(joint,id='joint')])
    import numpy as np
    assert np.allclose(result['components'][0]['probabilities'],[[.45,.05],[.05,.45]])
    spectral=records['model:spectrum']['payload']
    decoded=moments.decode(spectral)
    assert np.allclose(decoded['probabilities'],joint['values'])
    marginal=records['view:marginals']['payload']
    assert '3' not in marginal['moments']
    bounded=moments.query(marginal,['var:A'],{'var:B':.8},coordinates='tanh',probability=True)
    assert bounded['status']=='bounded'
    assert bounded['payload']['interval']==pytest.approx([.1,.9])
    likelihood=records['factor:report1']['payload']
    assert likelihood['role']=='likelihood_model' and likelihood['evidence_id']=='evidence:report1'
    assert records['factor:report1']['mode']=='hypothesis'
    assert records['model:response']['payload']['kind']=='legacy'
    assert records['model:response']['payload']['operational_support']=='unavailable'
    assert records['value:open_door']['payload']['value'] is None
    assert len(records['relation:parity']['payload']['arguments'])==3


def test_migration_deterministic_preserves_previous_outputs(tmp_path):
    a=migrate(SOURCE,tmp_path/'a.json',tmp_path/'ra.json')
    b=migrate(SOURCE,tmp_path/'b.json',tmp_path/'rb.json')
    assert a['target_sha256']==b['target_sha256']
    assert (tmp_path/'a.json').read_bytes()==(tmp_path/'b.json').read_bytes()
    assert migrate(SOURCE,tmp_path/'a.json',tmp_path/'ra.json')==a
    (tmp_path/'occupied.json').write_text('previous version')
    with pytest.raises(FlexorError) as err:migrate(SOURCE,tmp_path/'occupied.json',tmp_path/'new-receipt.json')
    assert err.value.reason_code=='output_exists'
    assert (tmp_path/'occupied.json').read_text()=='previous version'
    assert not (tmp_path/'new-receipt.json').exists()
    with pytest.raises(FlexorError):migrate(SOURCE,SOURCE,tmp_path/'bad-receipt.json')


def test_migration_unknown_content_and_dangling_provenance_retained(tmp_path):
    old=json.loads(SOURCE.read_text())
    old['records'][0]['payload']={'kind':'unknown_future_encoding','coefficient':.123,'meaning':'not inferable'}
    old['records'][0]['provenance']['derived_from']=['external:unavailable']
    source=tmp_path/'old.json';source.write_text(json.dumps(old))
    receipt=migrate(source,tmp_path/'new.json',tmp_path/'receipt.json')
    new=json.loads((tmp_path/'new.json').read_text())
    assert new['records'][0]['payload']['kind']=='legacy'
    assert new['records'][0]['payload']['original']==old['records'][0]['payload']
    assert receipt['unresolved_references']==[{'record_id':'fixture:source','field':'provenance.derived_from','ref':'external:unavailable','status':'retained_unresolved'}]
    assert new['records'][0]['provenance']['derived_from']==['external:unavailable']


def test_migration_rejects_malformed_and_semantically_invalid_source(tmp_path):
    old=json.loads(SOURCE.read_text())
    malformed=deepcopy(old);malformed['schema_version']='0.2.0'
    p=tmp_path/'malformed.json';p.write_text(json.dumps(malformed))
    with pytest.raises(ValidationError):migrate(p,tmp_path/'bad.json',tmp_path/'r.json')
    assert not (tmp_path/'bad.json').exists()
    malformed=deepcopy(old)
    next(r for r in malformed['records'] if r['id']=='model:positive')['payload']['probabilities']=[.6,.2,.2,.2]
    p=tmp_path/'invalid-probabilities.json';p.write_text(json.dumps(malformed))
    with pytest.raises(FlexorError) as err:migrate(p,tmp_path/'bad2.json',tmp_path/'r2.json')
    assert err.value.reason_code=='not_normalized' and not (tmp_path/'bad2.json').exists()
    invalid=deepcopy(old);invalid['records'].append(deepcopy(invalid['records'][0]))
    p=tmp_path/'duplicate.json';p.write_text(json.dumps(invalid))
    with pytest.raises(FlexorError) as err:migrate(p,tmp_path/'bad3.json',tmp_path/'r3.json')
    assert err.value.reason_code=='duplicate_legacy_id'


def test_v1_schema_discriminator_and_sort_semantics(tmp_path):
    migrate(SOURCE,tmp_path/'v1.json',tmp_path/'receipt.json')
    valid=json.loads((tmp_path/'v1.json').read_text())
    wrong=deepcopy(valid);wrong['records'][0]['payload']={'kind':'raw_expression','text':1}
    with pytest.raises(ValidationError):validate_collection(wrong)
    wrong=deepcopy(valid);wrong['records'][1]['sort']='valuation'
    with pytest.raises(FlexorError) as err:validate_collection(wrong)
    assert err.value.reason_code=='payload_sort_mismatch'
    checked=json.loads((ROOT/'configs/representation.schema.json').read_text())
    assert checked==schema()
