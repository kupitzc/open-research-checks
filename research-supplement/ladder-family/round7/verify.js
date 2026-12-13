"use strict";
// Independent reader: build positive CNFs, restrict them as clauses, and
// validate declared thresholds in increasing support order. No search imports.
const fs=require("node:fs");
const zlib=require("node:zlib");
function bits(mask) {
  const out=[];
  while(mask) {const b=mask&-mask;mask^=b;out.push(31-Math.clz32(b));}
  return out;
}
function demand(ok,msg) {if (!ok) throw Error(msg);}

function verify(doc) {
  const k=doc.width;
  demand(Number.isInteger(k)&&k>=2&&k<=6,"width out of range");
  const V=2*k,low=(1<<V)-1;
  const endpoints=[];
  for (let j=0;j<k;j++) endpoints.push((1<<(2*j))|(1<<(2*j+1)));
  for (let j=0;j<k-1;j++) for(let s=0;s<=1;s++) endpoints.push((1<<(2*j+s))|(1<<(2*j+s+2)));
  const E=endpoints.length, proved=new Map(), simpleMemo=new Map();
  function canonical(e,p) {
    let best=Infinity;
    for(const rev of [0,1]) for(const flip of [0,1]) {
      const tr=v=>2*(rev?k-1-Math.floor(v/2):Math.floor(v/2))+((v%2)^flip);
      let ee=0,pp=0;
      for(const v of bits(p)) pp|=1<<tr(v);
      for(const i of bits(e)) {
        const [v,w]=bits(endpoints[i]);
        const j=endpoints.indexOf((1<<tr(v))|(1<<tr(w)));
        demand(j>=0,"invalid symmetry");
        ee|=1<<j;
      }
      best=Math.min(best,(ee<<V)|pp);
    }
    return best;
  }
  function rawRows(code) {
    const e=code>>V,p=code&low,result=[];
    for(let v=0;v<V;v++) {
      let clause=p&(1<<v);
      for(const edge of bits(e)) if(endpoints[edge]&(1<<v)) clause|=1<<(V+edge);
      if(clause) result.push([v,clause]);
    }
    return result;
  }
  function simple(code) {
    if(simpleMemo.has(code)) return simpleMemo.get(code);
    const rows=rawRows(code), support=rows.reduce((v,[,r])=>v|r,0);
    const vars=bits(support), adj=new Map();
    for(const v of vars) {
      const co=rows.reduce((a,[,r])=> r&(1<<v)?a|r:a,0);
      adj.set(v,co&~(1<<v));
    }
    let ans=Math.max(0,vars.length-1);
    outer: for(const x of vars) for(const y of bits(adj.get(x))) {
      const l=adj.get(x)&~(adj.get(y)|(1<<y)), r=adj.get(y)&~(adj.get(x)|(1<<x));
      for(const a of bits(l)) if(r&~adj.get(a)) {ans++;break outer;}
    }
    simpleMemo.set(code,ans);
    return ans;
  }
  function cofactor(rows,x,t) {
    const mask=1<<x;
    const fixed=t?rows.filter(([,c])=>!(c&mask)):rows.map(([v,c])=>[v,c&~mask]);
    if(fixed.some(([,c])=>!c)) return {support:0,lb:0};
    const prime=fixed.filter(([,c],i)=>!fixed.some(([,r],j)=>i!==j&&(c&r)===r&&(r!==c||j<i)));
    let support=0;
    for(const [,c] of prime) support|=c;
    const variables=bits(support);
    const privateAt=new Set(), edges=[];
    for(const v of variables) {
      const places=prime.filter(([,c])=>c&(1<<v)).map(([u])=>u);
      if(places.length===1) privateAt.add(places[0]);
      else {
        demand(places.length===2,"invalid column incidence");
        const e=endpoints.indexOf((1<<places[0])|(1<<places[1]));
        demand(e>=0,"unexpected shared vertex pair");
        edges.push([e,...places]);
      }
    }
    const degrees=Array(V).fill(0);
    for(const [,a,b] of edges) {degrees[a]++;degrees[b]++;}
    let ce=0,cp=0,sharedCount=0;
    for(const [edge,a,b] of edges) {
      if(degrees[a]===1&&degrees[b]===1) continue;
      ce|=1<<edge;sharedCount++;
      if(privateAt.has(a)) cp|=1<<a;
      if(privateAt.has(b)) cp|=1<<b;
    }
    if(!ce) return {support,lb:Math.max(0,variables.length-1)};
    const child=canonical(ce,cp);
    const offset=variables.length-sharedCount-bits(cp).length;
    return {support,lb:offset+Math.max(proved.get(child)||0,simple(child))};
  }
  let cases=0;
  for(const [code,target] of doc.states) {
    demand(Number.isInteger(code)&&Number.isInteger(target)&&target>0&&!proved.has(code),"invalid declaration");
    const e=code>>V,p=code&low;
    demand(e>0&&e<(1<<E)&&canonical(e,p)===code,"invalid state key");
    const rows=rawRows(code), inputs=bits(rows.reduce((a,[,r])=>a|r,0));
    demand(rows.every(([,r],i)=>!rows.some(([,g],j)=>i!==j&&(r&g)===g)),"non-prime state");
    const ch=new Map();
    let lb=simple(code);
    for(const x of inputs) {
      const a=cofactor(rows,x,0),b=cofactor(rows,x,1);
      ch.set(2*x,a);ch.set(2*x+1,b);
      if(inputs.length>=2) lb=Math.max(lb,1+Math.max(a.lb,b.lb));
      if(inputs.length>=3) lb=Math.max(lb,2+Math.min(a.lb,b.lb));
    }
    if(lb<target&&inputs.length>=3) {
      for(let i=0;i<inputs.length;i++) for(let j=0;j<i;j++) {
        const x=inputs[i],y=inputs[j];
        for(const a of [0,1]) for(const b of [0,1]) {
          let witness=false;
          for(const [u,v,cu,cv] of [[x,y,a,b],[y,x,b,a]]) {
            const fan=1+Number(Boolean(ch.get(2*v+cv).support&(1<<u)));
            for(const s of [0,1]) {
              if(ch.get(2*u+s).lb+fan+Number(s===cu)>=target) witness=true;
            }
          }
          demand(witness,"open signed first gate at state "+code+" target "+target);
          cases++;
        }
      }
      lb=target;
    }
    demand(lb>=target,"invalid node threshold");
    proved.set(code,target);
  }
  const root=canonical((1<<E)-1,low);
  demand(proved.get(root)===doc.lower,"root not established");
  return {width:k,lower:doc.lower,declarations:proved.size,checkedSignedCases:cases};
}
if(require.main===module) {
  const path=process.argv[2]||"proof37.json.gz";
  const doc=JSON.parse(zlib.gunzipSync(fs.readFileSync(path)));
  console.log(JSON.stringify(verify(doc)));
}
module.exports={verify};
