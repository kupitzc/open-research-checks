"use strict";
const fs=require("node:fs"),zlib=require("node:zlib");
function indices(x) {
 const z=[];while(x){const b=x&-x;x^=b;z.push(31-Math.clz32(b));}return z;
}
function save(s,lower,path,endOnly=false,preexisting=null,addEndOne=false) {
 const declared=new Map(preexisting||[]),leaves=new Map();
 const weight=q=>indices(Math.floor(q/s.sv)).length+indices(q%s.sv).length;
 const leaf=q=>{
  if(!leaves.has(q))leaves.set(q,s.cheap(Math.floor(q/s.sv),q%s.sv));
  return leaves.get(q);
 };
 const known=c=>c.code?c.off+Math.max(leaf(c.code),declared.get(c.code)||0):c.hi;
 const penalty=(c,t)=>Math.max(0,t-known(c));
 function need(c,t){if(known(c)<t)prove(c.code,t-c.off);}
 // The parent class reconstructs raw terminal survival and folded child
 // coordinates; attach the packed solver's settled bound for witness choice.
 s.descriptor=(e,p)=>{
  const code=s.canonical(e,p),val=s.value(e,p);
  return {code,hi:val,lo:val,off:0};
 };
 function prove(code,target) {
  if(target<=Math.max(leaf(code),declared.get(code)||0))return;
  declared.set(code,target);
  const e=Math.floor(code/s.sv),p=code%s.sv, {vars,children:ch}=s.facts(e,p);
  const options=[];
  for(const x of vars) {
   const a=ch[2*x],b=ch[2*x+1];
   if(a.hi+1>=target)options.push([[a,target-1]]);
   if(b.hi+1>=target)options.push([[b,target-1]]);
   if(Math.min(a.hi,b.hi)+2>=target)options.push([[a,target-2],[b,target-2]]);
  }
  if(options.length) {
   const cost=list=>list.reduce((v,[c,t])=>v+penalty(c,t)**2,0);
   options.sort((a,b)=>cost(a)-cost(b)||a.length-b.length);
   for(const [c,t] of options[0])need(c,t);
   return;
  }
  function survives(c,x){return x<s.v?c.sP&(1<<x):c.sE&(1<<(x-s.v));}
  for(let i=0;i<vars.length;i++)for(let j=0;j<i;j++){
   const x=vars[i],y=vars[j];
   for(let a=0;a<2;a++)for(let b=0;b<2;b++){
    const dx=1+Number(Boolean(survives(ch[2*y+b],x))),dy=1+Number(Boolean(survives(ch[2*x+a],y)));
    const opts=[[ch[2*x+a],target-dx-1],[ch[2*x+1-a],target-dx],
                [ch[2*y+b],target-dy-1],[ch[2*y+1-b],target-dy]];
    let pick=null,best=Infinity;
    for(const option of opts){const [c,t]=option;if(c.hi<t)continue;
      const w=penalty(c,t);if(w<best){best=w;pick=option;}}
    if(!pick)throw Error("first-gate extraction failed");
    need(...pick);
   }
  }
 }
 s.time=Infinity;
 const root=s.canonical(s.se-1,s.sv-1);
 if(endOnly&&!declared.has(root)) {
  const cofactor=s.child(s.se-1,s.sv-1,0,0);
  if(cofactor.hi+1<lower)throw Error("end restriction insufficient");
  need(cofactor,lower-1);
  declared.set(root,lower);
 } else prove(root,lower);
 if(addEndOne) {
  const one=s.child(s.se-1,s.sv-1,0,1);
  need(one,one.hi);
  console.log(JSON.stringify({endOne:{cofactor:one.hi,core:one.code,offset:one.off,
     normalizedThreshold:one.hi-one.off}}));
 }
 const states=[...declared].sort((a,b)=>weight(a[0])-weight(b[0])||a[0]-b[0]);
 const raw=Buffer.from(JSON.stringify({width:s.k,lower,states}));
 const zipped=zlib.gzipSync(raw,{level:9});
 fs.writeFileSync(path,zipped);
 console.log(JSON.stringify({path,states:states.length,rawBytes:raw.length,gzipBytes:zipped.length,
  digest:require("node:crypto").createHash("sha256").update(zipped).digest("hex")}));
}
module.exports={save};
