"""Second numerical implementation and the exploratory coordinate-change control."""
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

root = Path(__file__).resolve().parent
run = Path(sys.argv[1]).resolve()
seal = json.loads((run/"seal.json").read_bytes())
results = json.loads((run/"results.json").read_bytes())
assert hashlib.sha256((run/"seal.json").read_bytes()).hexdigest() == results["seal_sha256"]
for label,directory in (("source_sha256",root),("file_sha256",run)):
    assert all(hashlib.sha256((directory/f).read_bytes()).hexdigest()==s for f,s in seal[label].items())

def score_node(x, p, selected, holdout):
    w1,b1,w2,b2,w3,b3 = p
    # Independent, channels-first convention. The lesion deletes a coordinate
    # and its outgoing weights from the product instead of setting it to zero.
    a=np.maximum(0,w1.T@x.T+b1[:,None])
    pre=w2.T@a+b2[:,None]
    score=(w3.T@np.maximum(0,pre)).ravel()+b3.item()
    path_scores=a*(w2@((pre>0)*w3))
    choice=int(np.argmax(np.abs(path_scores[:,~holdout]).mean(axis=1)))
    chosen=choice if selected is None else selected
    keep=np.arange(a.shape[0])!=chosen
    newpre=w2[keep,:].T@a[keep,:]+b2[:,None]
    after=(w3.T@np.maximum(0,newpre)).ravel()+b3.item()
    return (choice,score>=0,(score-path_scores[chosen]>=0)!=(score>=0),
            after>=0,((pre>0)!=(newpre>0)).any(axis=0),score)

def counts(flags, observed):
    return [int(x.sum()) for x in (flags&observed, flags&~observed, ~flags&observed, ~flags&~observed)]

mask=np.arange(8192)
bits=(mask[:,None] & (1<<np.arange(13)))!=0
x=bits*2.-1.
# Per-vertex incidence read directly from the six-vertex ladder.
incidence=((0,6,7,8),(1,6,9,10),(2,7,11),(3,8,12),(4,9,11),(5,10,12))
ground=np.logical_and.reduce([np.any(bits[:,v],axis=1) for v in incidence])
summary={}
for s in ("41","42","43"):
    with np.load(run/f"weights-{s}.npz",allow_pickle=False) as archive:
        p=[archive[k] for k in ("w1","b1","w2","b2","w3","b3")]
    with (run/f"predictions-{s}.csv").open() as stream: predictions=list(csv.DictReader(stream))
    with (run/f"outcomes-{s}.csv").open() as stream: outcomes=list(csv.DictReader(stream))
    def field(rows,k):return np.array([int(r[k]) for r in rows])
    assert np.array_equal(field(predictions,"mask"),mask) and np.array_equal(field(outcomes,"mask"),mask)
    hold=field(predictions,"holdout").astype(bool)
    expected=np.ones(len(mask),dtype=bool)
    expected[np.random.default_rng(20261212).permutation(len(mask))[:6144]]=False
    assert np.array_equal(expected,hold)
    old,intact,forecast,after,changed,score=score_node(x,p,None,hold)
    assert old==seal["choices"][s]["unit"]
    for actual, archived in ((ground,field(predictions,"truth")), (intact,field(predictions,"intact")),
            (forecast,field(predictions,"route_flip")), (after,field(outcomes,"after")),
            (intact!=after,field(outcomes,"flipped")),(changed,field(outcomes,"downstream_pattern_changed"))):
        assert np.array_equal(actual,archived)
    baseline=np.zeros(len(mask),dtype=bool)
    for split in (hold,~hold):
        ranked=sorted(mask[split],key=lambda i:(abs(score[i]),i))
        baseline[ranked[:forecast[split].sum()]]=True
    assert np.array_equal(baseline,field(predictions,"margin_flip"))
    for label,k in (("holdout",hold),("all",np.ones_like(hold))):
        known=results["runs"][s][label]
        for flags,name in ((forecast,"route"),(baseline,"margin"),(np.zeros_like(hold),"no_flip")):
            assert counts(flags[k],(intact!=after)[k])==[known[name][j] for j in ("tp","fp","fn","tn")]
        assert ((intact==ground)&k).sum()==known["intact_correct"]
        assert (changed & k & (forecast!=(intact!=after))).sum()==known["route_errors_with_gate_change"]
    # Exploratory follow-up, added after the original reveal. Old unit i moves
    # to i+7 in layer one and j+3 in layer two. Both layers get positive gains.
    o1=(np.arange(32)-7)%32
    o2=(np.arange(16)-3)%16
    g1=2.0**(np.arange(32)%5-2)
    g2=2.0**(np.arange(16)%5-2)
    w1,b1,w2,b2,w3,b3=p
    transformed=(w1[:,o1]*g1,b1[o1]*g1,w2[np.ix_(o1,o2)]*g2/g1[:,None],
                 b2[o2]*g2,w3[o2]/g2[:,None],b3)
    new,new_intact,new_forecast,new_after,_,new_score=score_node(x,transformed,None,hold)
    assert new==(old+7)%32 and np.allclose(score,new_score,atol=1e-9,rtol=1e-12)
    assert all(np.array_equal(a,b) for a,b in ((intact,new_intact),(forecast,new_forecast),(after,new_after)))
    same_slot=score_node(x,transformed,old,hold)[3]
    summary[s]={"old_unit":old,"mapped_unit":new,"intact_output_disagreements":int((intact!=new_intact).sum()),
                "forecast_disagreements":int((forecast!=new_forecast).sum()),
                "matched_lesion_disagreements":int((after!=new_after).sum()),
                "same_slot_lesion_disagreements":int((same_slot!=after).sum()),
                "maximum_intact_logit_difference":float(np.max(abs(score-new_score)))}
(run/"coordinate-check.json").write_text(json.dumps(summary,indent=2)+"\n", encoding="utf-8")
print("Verified 24,576 forecasts, outcomes, margin calls, labels and all confusion counts.")
print(json.dumps(summary,indent=2))
