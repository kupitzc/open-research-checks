"""Offline replay inspector rendered only from supplied summaries and saved traces."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from .errors import FlexorError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MAX_TRACE_BYTES = 32 * 1024 * 1024


def _inside(path, base):
    try:
        path.relative_to(base)
        return True
    except ValueError:
        return False


def _read_trace(value, base):
    if isinstance(value, (dict, list)):
        return deepcopy(value)
    if value is None:
        return {"trace_error": "No recorded trace was supplied."}
    if not isinstance(value, str):
        return {"trace_error": "Unsupported trace reference type."}
    candidate = Path(value)
    if candidate.suffix.lower() != '.json' or any(word in candidate.name.lower() for word in ('credentials', 'password', 'secret', 'access_token', 'refresh_token')):
        return {"trace_error": "Only nonsensitive JSON trace files are admitted.", "reference": value}
    candidate = (base / candidate).resolve() if not candidate.is_absolute() else candidate.resolve()
    if not _inside(candidate, base) or candidate.is_symlink():
        return {"trace_error": "Trace reference is outside the permitted source tree.", "reference": value}
    if not candidate.is_file():
        return {"trace_error": "Recorded trace file is missing.", "reference": value}
    if candidate.stat().st_size > MAX_TRACE_BYTES:
        return {"trace_error": "Trace exceeds the 32 MiB embedding limit; inspect the retained file.", "reference": value, "bytes": candidate.stat().st_size}
    try:
        return json.loads(candidate.read_text(encoding="utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        return {"trace_error": "Trace is not valid UTF-8 JSON.", "reference": value, "detail": str(exc)}


def _payload(summary, traces, base_dir):
    if isinstance(summary, (str, Path)):
        path = Path(summary).resolve()
        summary = json.loads(path.read_text(encoding="utf-8"))
        if base_dir is None:
            base_dir = PROJECT_ROOT if _inside(path, PROJECT_ROOT) else path.parent
    if not isinstance(summary, dict):
        raise FlexorError("invalid_handoff_summary", "Inspector needs a dictionary or JSON summary file")
    base = Path(base_dir or PROJECT_ROOT).resolve()
    data = deepcopy(summary)
    demos = data.get("demonstrations", [])
    if isinstance(demos, dict):
        demos = [{"name": k, **(v if isinstance(v, dict) else {"trace": v})} for k, v in demos.items()]
    resolved = []
    for i, demo in enumerate(demos):
        demo = deepcopy(demo) if isinstance(demo, dict) else {"name": str(demo)}
        key = demo.get("id", demo.get("name", f"D{i+1}"))
        supplied = traces.get(key) if isinstance(traces, dict) else traces[i] if isinstance(traces, list) and i < len(traces) else None
        if supplied is None and isinstance(traces, dict):
            supplied = traces.get(f"D{i+1}")
        reference = demo.get("trace", demo.get("trace_path"))
        demo["trace_data"] = _read_trace(supplied if supplied is not None else reference, base)
        resolved.append(demo)
    data["demonstrations"] = resolved
    data["inspector"] = {"mode": "offline_recorded_replay", "generated_utc": datetime.now(timezone.utc).isoformat(),
                         "status_source": "supplied handoff summary; no completion inferred",
                         "network": "none", "live_computation": False,
                         "trace_errors": sum(isinstance(d["trace_data"], dict) and "trace_error" in d["trace_data"] for d in resolved)}
    return data


def generate_inspector(summary, output_path, traces=None, *, base_dir=None):
    """Write one offline HTML file; arbitrary source text never becomes markup."""
    data = _payload(summary, traces, base_dir)
    serialized = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    # HTML parser termination is prevented even before JS parses this data block.
    embedded = serialized.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    document = HTML.replace("__FLEXOR_DATA__", embedded)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    # This file is mission-owned; callers preserve prior exports by new directories.
    output.write_text(document, encoding="utf-8")
    return {"path": str(output.resolve()), "bytes": output.stat().st_size, "sha256": hashlib.sha256(document.encode()).hexdigest(),
            "mode": "offline_recorded_replay", "demonstrations": len(data["demonstrations"]), "trace_errors": data["inspector"]["trace_errors"],
            "reported_status": data.get("status", "not supplied")}


HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; img-src data:; object-src 'none'; frame-src 'none'; base-uri 'none'; form-action 'none'">
<title>Flexor v1 · Recorded evidence</title>
<style>
:root{color-scheme:dark;--bg:#0b111b;--panel:#121d2d;--raised:#18263a;--line:#2b3b53;--text:#eaf0f8;--muted:#aab9cb;--accent:#87c9ef;--green:#93d8b2;--amber:#f5cd83;--red:#ffaea8;--mono:ui-monospace,SFMono-Regular,Consolas,monospace}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}a{color:var(--accent)}button,input,select{font:inherit}button{cursor:pointer}button:focus-visible,input:focus-visible,select:focus-visible,a:focus-visible{outline:3px solid var(--amber);outline-offset:3px}header{padding:42px max(5vw,20px) 26px;border-bottom:1px solid var(--line);background:linear-gradient(125deg,#15283c,#111a29)}.eyebrow{color:var(--accent);text-transform:uppercase;letter-spacing:.16em;font-size:12px;font-weight:700}h1{font-size:clamp(30px,4vw,52px);letter-spacing:-.035em;line-height:1.15;margin:12px 0}h2{font-size:24px;letter-spacing:-.02em;margin:0 0 18px}h3{font-size:17px;margin:0 0 12px}.lead{max-width:950px;color:var(--muted);margin:12px 0}.statusline{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-top:20px}.badge{display:inline-block;border:1px solid var(--line);border-radius:999px;padding:3px 10px;font-size:12px;color:var(--muted);white-space:nowrap;background:#0d1724}.badge.good{color:var(--green);border-color:#365c4d}.badge.warn{color:var(--amber);border-color:#6b5637}.badge.bad{color:var(--red);border-color:#70433f}.muted{color:var(--muted)}.small{font-size:12px}.notice{border-left:3px solid var(--amber);padding:12px 16px;background:#252334;border-radius:3px;margin:18px 0;color:#e8d9bc}nav{display:flex;gap:16px;flex-wrap:wrap;padding:14px max(5vw,20px);background:#0e1724;border-bottom:1px solid var(--line)}nav a{text-decoration:none;font-size:13px;font-weight:600}main{max-width:1480px;margin:auto;padding:30px max(4vw,18px) 70px}section{margin-bottom:38px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:18px 0}.card,.panel{background:var(--panel);border:1px solid var(--line);border-radius:9px;padding:18px}.metric{font:700 32px/1.2 var(--mono);margin-top:6px}.panel{margin:12px 0}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}.grid>div{min-width:0}.wide{grid-column:1/-1}pre{font:12px/1.6 var(--mono);white-space:pre-wrap;overflow-wrap:anywhere;background:#0b1523;border:1px solid #263750;border-radius:5px;padding:14px;margin:9px 0;color:#c9ddf4;max-height:460px;overflow:auto}.answer{white-space:pre-wrap;font-size:15px;line-height:1.75;background:#122c2c;border-left:3px solid var(--green);padding:16px;border-radius:3px}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;min-width:600px}th,td{text-align:left;vertical-align:top;padding:12px;border-bottom:1px solid var(--line);font-size:13px}th{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.08em;position:sticky;top:0;background:var(--panel)}td:first-child{font-weight:600}tr:last-child td{border-bottom:0}.search{padding:9px 12px;width:min(100%,390px);background:#0d1724;border:1px solid var(--line);color:var(--text);border-radius:5px;margin-bottom:12px}.tabs{display:flex;gap:8px;flex-wrap:wrap}.tabs button,.plainbtn{color:var(--text);background:var(--raised);border:1px solid var(--line);border-radius:5px;padding:8px 12px}.tabs button[aria-pressed=true]{background:#254762;border-color:var(--accent)}.toolbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:18px 0}.toolbar select{min-width:280px;max-width:100%;padding:9px;background:#0c1726;color:var(--text);border:1px solid var(--line);border-radius:5px}details{border-top:1px solid var(--line);padding:10px 0}summary{cursor:pointer;color:var(--accent);font-weight:600}.flow{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0;color:var(--muted);font-size:12px}.flow span{border:1px solid var(--line);padding:4px 10px;border-radius:4px}.empty{color:var(--muted);font-style:italic;padding:12px 0}.list{padding-left:22px}.list li{margin-bottom:8px}.footer{border-top:1px solid var(--line);padding-top:18px;color:var(--muted);font-size:12px}.json-toggle{font-size:12px;margin:5px 0}.sr-only{position:absolute;width:1px;height:1px;padding:0;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}@media(max-width:850px){.grid{grid-template-columns:1fr}header{padding-top:28px}.toolbar select{min-width:0;width:100%}.metric{font-size:25px}main{padding-top:22px}}@media print{body{background:white;color:black}nav,.tabs,.toolbar,.plainbtn,.search{display:none}header,.panel,.card,pre,.answer{background:white;color:black;border-color:#aaa}pre{max-height:none}.muted,.small{color:#555}section{break-inside:avoid}a{color:#24506d}}
</style></head><body>
<header><div class="eyebrow">Flexor v1 · Research system</div><h1>Follow the evidence.</h1><p class="lead">Information enters as data. Typed models compute and learn. Source revision changes numerical state. This inspector replays the saved receipts.</p><div class="statusline"><span id="overall-status" class="badge">Status not supplied</span><span id="status-reason"></span></div><p class="small muted" id="generation"></p></header>
<nav aria-label="Inspector sections"><a href="#overview">Readout</a><a href="#run">Run it</a><a href="#capabilities">Capabilities</a><a href="#demonstrations">Demonstrations</a><a href="#checks">Verification</a><a href="#costs">Costs & loss</a><a href="#limits">Limits & files</a></nav>
<main><noscript><div class="notice">JavaScript is disabled. This offline viewer requires local JavaScript to display its embedded saved data. No network requests are made. Read RETURN_FOR_MIRA.md and the JSON traces directly.</div></noscript>
<section id="overview"><h2>Recorded run, inspectable state</h2><div class="notice"><strong>Offline replay.</strong> This page shows saved outputs, not a live session. Selecting a demonstration does not ingest evidence, run inference, contact a model, or change knowledge.</div><div id="overview-cards" class="cards"></div><div id="examples"></div></section>
<section id="run"><h2>Exact tested launch commands</h2><p class="muted">Commands and verification labels come from the handoff summary. Missing launch evidence stays visible.</p><div id="commands" class="grid"></div></section>
<section id="capabilities"><h2>What computes</h2><label class="sr-only" for="cap-filter">Filter capabilities</label><input id="cap-filter" class="search" placeholder="Filter capability, status, or evidence"><div class="panel scroll" id="cap-table"></div></section>
<section id="demonstrations"><h2>Inspect an actual demonstration</h2><div class="flow"><span>Raw input</span><span>→ typed records</span><span>→ numerical update</span><span>→ persistent source lineage</span><span>→ grounded answer</span></div><div id="demo-tabs" class="tabs" aria-label="Demonstrations"></div><div id="demo-intro" class="panel"></div><div class="toolbar"><label for="step-select">Recorded step</label><select id="step-select"></select><button id="previous-step" class="plainbtn">Previous</button><button id="next-step" class="plainbtn">Next</button></div><div id="step-content" class="grid"></div><div id="demo-details"></div></section>
<section id="checks"><h2>Verification and failures</h2><p class="muted">Kernel arithmetic, interface fidelity, held-out language behavior, and empirical usefulness are separate questions. Skipped or blocked checks are not passes.</p><div id="check-counts" class="cards"></div><div id="check-table" class="panel scroll"></div><div id="failures"></div></section>
<section id="costs"><h2>Costs and what was lost</h2><div class="notice">An active sparse view can be small while the full retained system is larger. Numeric coefficients, indices, metadata, decoder/basis, source archive, process memory, and retrieval work are separate costs. Source recovery uses retained information; it does not reconstruct information that was destroyed.</div><div id="cost-content"></div></section>
<section id="limits"><h2>Limits, provenance, and files</h2><div id="limitations"></div><div id="paths"></div><details><summary>Complete supplied summary</summary><div id="summary-json"></div></details></section>
<div class="footer">Every displayed claim is supplied run data. The viewer adds organization, never a completion verdict. Model-conditional exactness does not establish that a model is true, that language understanding is general, or that compression is advantageous.</div>
</main><script id="flexor-data" type="application/json">__FLEXOR_DATA__</script>
<script>
"use strict";
const DATA = JSON.parse(document.getElementById("flexor-data").textContent);
const $ = id => document.getElementById(id);
const pretty = value => typeof value === "string" ? value : JSON.stringify(value,null,2);
function element(tag,text,cls){const node=document.createElement(tag);if(text!==undefined&&text!==null)node.textContent=String(text);if(cls)node.className=cls;return node;}
function clear(node){node.replaceChildren();}
function stateClass(status){const s=String(status||"").toLowerCase();if(["passed","pass","exact","complete v1","complete","verified"].includes(s))return "good";if(["failed","fail","rejected","inconsistent"].includes(s))return "bad";return "warn";}
function badge(status){return element("span",status||"not supplied","badge "+stateClass(status));}
function jsonBlock(parent,value,label){if(value===undefined||value===null){parent.append(element("p","Not recorded in this trace.","empty"));return;}if(label)parent.append(element("h3",label));const text=pretty(value);const pre=element("pre",text.length>60000?text.slice(0,60000)+"\n… Display shortened. Expand to inspect all recorded data.":text);parent.append(pre);if(text.length>60000){const b=element("button","Show complete recorded JSON","plainbtn json-toggle");b.addEventListener("click",()=>{pre.textContent=text;b.remove();});parent.append(b);}}
function details(parent,title,value,open=false){const d=element("details");d.open=open;d.append(element("summary",title));const box=element("div");jsonBlock(box,value);d.append(box);parent.append(d);return d;}
function panel(title){const p=element("div",null,"panel");p.append(element("h3",title));return p;}
function countCards(parent,counts){clear(parent);if(!counts||!Object.keys(counts).length){parent.append(element("p","No check counts supplied.","empty"));return;}Object.entries(counts).forEach(([k,v])=>{const c=element("div",null,"card");c.append(element("div",k.replaceAll("_"," "),"muted small"),element("div",typeof v==="number"?v:pretty(v),"metric"));parent.append(c);});}
function table(parent,columns,rows){clear(parent);if(!rows.length){parent.append(element("p","No records supplied.","empty"));return;}const t=element("table"),head=element("thead"),tr=element("tr");columns.forEach(c=>tr.append(element("th",c[0])));head.append(tr);t.append(head);const body=element("tbody");rows.forEach(row=>{const r=element("tr");columns.forEach(c=>{const cell=element("td");const value=typeof c[1]==="function"?c[1](row):row[c[1]];if(c[0].toLowerCase()==="status")cell.append(badge(value));else cell.textContent=value===undefined||value===null?"Not supplied":typeof value==="object"?pretty(value):String(value);r.append(cell);});body.append(r);});t.append(body);parent.append(t);}
$("overall-status").replaceWith(Object.assign(badge(DATA.status),{id:"overall-status"}));$("status-reason").textContent=DATA.reason||"No completion rationale supplied.";$("generation").textContent="Generated "+DATA.inspector.generated_utc+" · No network · Saved traces only";
const ver=DATA.verification||{},counts=ver.counts||{};countCards($("overview-cards"),Object.keys(counts).length?counts:{"Demonstration records":(DATA.demonstrations||[]).length,"Missing trace files":DATA.inspector.trace_errors});
if(DATA.examples)details($("examples"),"Concrete recorded changes",DATA.examples,true);
const commandData=DATA.commands||{};if(!Object.keys(commandData).length)$("commands").append(element("p","No tested launch commands were supplied.","empty"));Object.entries(commandData).forEach(([platform,value])=>{const box=panel(platform.toUpperCase());jsonBlock(box,value);const b=element("button","Select command text","plainbtn");b.addEventListener("click",()=>{const p=box.querySelector("pre");if(p){const r=document.createRange();r.selectNodeContents(p);const s=window.getSelection();s.removeAllRanges();s.addRange(r);}});box.append(b);$("commands").append(box);});
const capabilities=Array.isArray(DATA.capabilities)?DATA.capabilities:[];function showCaps(){const query=$("cap-filter").value.toLowerCase();table($("cap-table"),[["Capability",r=>r.name||r.capability],["Status","status"],["Executed evidence",r=>r.evidence||r.check||r.demo],["Scope / limitation",r=>r.limitation||r.limitations||r.notes||""]],capabilities.filter(r=>pretty(r).toLowerCase().includes(query)));}$("cap-filter").addEventListener("input",showCaps);showCaps();
let activeDemo=0,activeStep=0;const demos=DATA.demonstrations||[];function stepsOf(trace){if(Array.isArray(trace))return trace;if(Array.isArray(trace.steps))return trace.steps;if(Array.isArray(trace.cases))return trace.cases.map(c=>({...c,method:c.method||String(c.id||"Case")+" · unseen text",input:{source:c.source,question:c.question},output:c.answer||c.ingestion||{}}));return [{method:"recorded trace",output:trace}];}
function showDemo(index){activeDemo=index;activeStep=0;const demo=demos[index],trace=demo.trace_data||{};clear($("demo-intro"));$("demo-intro").append(element("h3",demo.name||demo.id||"Demonstration"),badge(demo.status||trace.status));if(demo.description)$("demo-intro").append(element("p",demo.description));if(trace.trace_error)$("demo-intro").append(element("p",trace.trace_error,"notice"));if(demo.trace||demo.trace_path)$("demo-intro").append(element("p","Recorded file: "+String(demo.trace||demo.trace_path),"small muted"));if(trace.started||trace.finished)$("demo-intro").append(element("p",String(trace.started||"")+" → "+String(trace.finished||""),"small muted"));document.querySelectorAll("#demo-tabs button").forEach((b,i)=>b.setAttribute("aria-pressed",String(i===index)));const steps=stepsOf(trace);clear($("step-select"));steps.forEach((step,i)=>{const option=element("option",String(i+1)+". "+(step.method||step.operation||step.name||"Recorded event"));option.value=String(i);$("step-select").append(option);});clear($("demo-details"));if(trace.checks)details($("demo-details"),"Demonstration checks and expected/actual values",trace.checks);if(trace.costs)details($("demo-details"),"Recorded demonstration costs",trace.costs);Object.entries(trace).forEach(([key,value])=>{if(!["steps","checks","costs","name","status","started","finished"].includes(key))details($("demo-details"),key.replaceAll("_"," "),value);});showStep(0);}
function showStep(index){const trace=demos[activeDemo].trace_data||{},steps=stepsOf(trace);activeStep=Math.max(0,Math.min(index,steps.length-1));const step=steps[activeStep]||{},output=step.output||step.answer||step.result||{},state=step.state||step.snapshot;$("step-select").value=String(activeStep);clear($("step-content"));const source=panel("1 · Input received");jsonBlock(source,step.input||step.raw_input||step.raw_text||step.source||null);$("step-content").append(source);const commit=panel("2 · Typed interpretation and receipt");commit.append(badge((step.ingestion||output).status||step.status));if(step.interpreted_document)jsonBlock(commit,step.interpreted_document,"Checked typed records");jsonBlock(commit,step.ingestion||(output.results?{answer_id:output.answer_id,snapshot_revision:output.snapshot_revision,status:output.status}:output));if(step.field_checks)details(commit,"Recorded field checks",step.field_checks);if(step.unresolved_count!==undefined)commit.append(element("p","Unresolved operations: "+step.unresolved_count,"small muted"));if(step.elapsed_ms!==undefined)commit.append(element("p","Recorded elapsed milliseconds: "+step.elapsed_ms,"small muted"));$("step-content").append(commit);
const numeric=panel("3 · Computed numerical state");if(output.results){output.results.forEach(r=>{numeric.append(badge(r.status));jsonBlock(numeric,r.payload,r.operation||"Numeric result");details(numeric,"Uncertainty and scope",{uncertainty:r.uncertainty,scope:r.scope});});}else if(state&&state.records){const records=Object.values(state.records);const computed=records.filter(r=>["belief_component","gaussian_state","parameter_posterior","forecast","boolean_moments","response_cache"].includes(r.kind)||r.sort==="distribution");jsonBlock(numeric,computed.map(r=>({id:r.id,kind:r.kind,version:r.version,digest:r.digest,payload:r.payload})));}else jsonBlock(numeric,step.numeric_state||step.numeric||null);if(step.numeric_state_unchanged!==undefined)numeric.append(element("p","Saved check — numerical state unchanged: "+String(step.numeric_state_unchanged),"small muted"));$("step-content").append(numeric);
const language=panel("4 · Grounded answer");if(output.text||step.text)language.append(element("div",output.text||step.text,"answer"));else language.append(element("p","No linguistic answer was emitted by this step. Select an ask/query step to inspect one.","empty"));if(output.render_receipt)details(language,"Language rendering receipt",output.render_receipt);if(output.sources)details(language,"Source references and spans",output.sources);$("step-content").append(language);
const lineage=panel("Sources, recovery, loss, and dependencies");lineage.classList.add("wide");if(output.results)jsonBlock(lineage,output.results.map(r=>({operation:r.operation,read_set:r.read_set,evidence_ids:r.evidence_ids,assumption_ids:r.assumption_ids,view_refs:r.view_refs,loss:r.loss,diagnostics:r.diagnostics})));else jsonBlock(lineage,{dependencies:output.dependencies||state?.dependencies,active_events:output.active_events||state?.active_events,changes:output.changes,diagnostics:output.diagnostics});if(state)details(lineage,"Full saved typed state",state);details(lineage,"Complete recorded step",step);$("step-content").append(lineage);$("previous-step").disabled=activeStep===0;$("next-step").disabled=activeStep>=steps.length-1;}
demos.forEach((d,i)=>{const b=element("button",d.id||String(d.name||"D"+(i+1)).split("_")[0]);b.setAttribute("aria-pressed","false");b.addEventListener("click",()=>showDemo(i));$("demo-tabs").append(b);});$("step-select").addEventListener("change",e=>showStep(Number(e.target.value)));$("previous-step").addEventListener("click",()=>showStep(activeStep-1));$("next-step").addEventListener("click",()=>showStep(activeStep+1));if(demos.length)showDemo(0);else{$("demo-intro").append(element("p","No demonstration traces supplied.","empty"));document.querySelector(".toolbar").hidden=true;}
countCards($("check-counts"),counts);let groups=ver.groups||ver.checks||[];if(!Array.isArray(groups))groups=Object.entries(groups).map(([name,v])=>typeof v==="object"?{name,...v}:{name,status:v});table($("check-table"),[["Group",r=>r.id||r.group||r.name],["Status","status"],["Evidence / counts",r=>r.evidence||r.counts||r.checks||r.description],["Limitations",r=>r.limitation||r.reason||r.notes||""]],groups);details($("failures"),"Full verification record and preserved failure history",ver);if(DATA.failures)details($("failures"),"Additional failures / blockers",DATA.failures,true);
if(DATA.costs)jsonBlock($("cost-content"),DATA.costs);else $("cost-content").append(element("p","No cost measurements supplied.","empty"));if(DATA.comparison)details($("cost-content"),"Empirical comparison, including negative results",DATA.comparison,true);
const limits=Array.isArray(DATA.limitations)?DATA.limitations:DATA.limitations?[DATA.limitations]:["No limitations were supplied. This absence is not evidence of unrestricted capability."];const ul=element("ul",null,"list");limits.forEach(x=>ul.append(element("li",typeof x==="string"?x:pretty(x))));$("limitations").append(ul);details($("paths"),"Recorded paths and external asset requirements",{paths:DATA.paths,external_assets:DATA.external_assets});jsonBlock($("summary-json"),DATA);
</script></body></html>'''
