"use strict";
// Extract sufficient cofactor thresholds; the independent reader checks
// every declaration without the search memo or any stored cofactor arcs.
const fs=require("node:fs");
const zlib=require("node:zlib");
const {Ladder}=require("./lower");

function build(k) {
  const s=new Ladder(k);
  const declarations=new Map(), leaf=new Map();
  const pmask=(1<<s.V)-1;
  const rootE=(1<<s.E)-1;
  const optimum=s.solve().lower;

  function simple(code) {
    if (leaf.has(code)) return leaf.get(code);
    const e=code>>s.V,p=code&pmask,n=s.pop[e]+s.pop[p], f=s.frames[n];
    let v=(e<<s.V)|p,i=0;
    while(v) {const b=v&-v;v^=b;f.vars[i++]=31-Math.clz32(b);}
    const value=n-1+s.inducedPath(e,p,f,n);
    leaf.set(code,value);
    return value;
  }
  function known(child) {
    if (child.code===undefined) return child.full;
    return child.offset+Math.max(simple(child.code),declarations.get(child.code)||0);
  }
  function need(child,value) {
    if (value>known(child)) prove(child.code,value-child.offset);
  }
  function prove(code,target) {
    if (target<=Math.max(simple(code),declarations.get(code)||0)) return;
    const e=code>>s.V,p=code&pmask;
    declarations.set(code,target);
    const parent={support:new Int32Array(2*(s.E+s.V))}, children=[], vars=[];
    let inputs=(e<<s.V)|p;
    while(inputs) {
      const bit=inputs&-inputs,x=31-Math.clz32(bit);inputs^=bit;vars.push(x);
      for (let t=0;t<2;t++) {
        const ch={};
        ch.full=s.restriction(e,p,x,t,parent,ch);
        if (ch.e!==undefined) ch.code=s.canonical(ch.e,ch.p);
        children[2*x+t]=ch;
      }
    }
    const options=[];
    for (const x of vars) {
      const a=children[2*x], b=children[2*x+1];
      if (a.full+1>=target) options.push([[a,target-1]]);
      if (b.full+1>=target) options.push([[b,target-1]]);
      if (Math.min(a.full,b.full)+2>=target) options.push([[a,target-2],[b,target-2]]);
    }
    const penalty=(ch,t)=>Math.max(0,t-known(ch));
    if (options.length) {
      const cost=list=>list.reduce((v,[ch,t])=>v+penalty(ch,t)**2,0);
      options.sort((a,b)=>cost(a)-cost(b) || a.length-b.length);
      for (const [ch,t] of options[0]) need(ch,t);
      return;
    }
    for (let i=0;i<vars.length;i++) for (let j=0;j<i;j++) {
      const x=vars[i],y=vars[j];
      for (let cx=0;cx<2;cx++) for (let cy=0;cy<2;cy++) {
        const dx=1+Number(Boolean(parent.support[2*y+cy]&(1<<x)));
        const dy=1+Number(Boolean(parent.support[2*x+cx]&(1<<y)));
        const cand=[[children[2*x+cx],target-dx-1],[children[2*x+1-cx],target-dx],
                    [children[2*y+cy],target-dy-1],[children[2*y+1-cy],target-dy]];
        let best=null,bestCost=Infinity;
        for (const [ch,t] of cand) {
          if (ch.full<t) continue;
          const cost=penalty(ch,t);
          if (cost<bestCost) {bestCost=cost;best=[ch,t];}
        }
        if (!best) throw Error("Uncertified first gate in extraction");
        need(...best);
      }
    }
  }
  prove(s.canonical(rootE,pmask),optimum);
  const weight=code=>s.pop[code>>s.V]+s.pop[code&pmask];
  const states=[...declarations].sort((a,b)=>weight(a[0])-weight(b[0]) || a[0]-b[0]);
  return {width:k,lower:optimum,states};
}

if(require.main===module) {
  const k=Number(process.argv[2]||6), out=process.argv[3];
  if (!out) throw Error("Usage: node certificate.js WIDTH OUTPUT.json.gz");
  const data=build(k), raw=Buffer.from(JSON.stringify(data));
  const bytes=zlib.gzipSync(raw,{level:9});
  fs.writeFileSync(out,bytes);
  console.log(data.states.length,"declarations;",raw.length,"JSON bytes;",bytes.length,"gzip bytes");
}
module.exports={build};
