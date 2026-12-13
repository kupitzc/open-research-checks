"use strict";
// Resource-limited threshold search for protected ladder circuits.
// Uses the width-six oracle as an exact implementation of its lower rules.
const ix=x=>31-Math.clz32(x);
function pop(x) {
  x-=((x>>>1)&0x55555555);
  x=(x&0x33333333)+((x>>>2)&0x33333333);
  return (((x+(x>>>4))&0x0f0f0f0f)*0x01010101)>>>24;
}
function indices(s) {
  const out=[];
  while(s) {const b=s&-s;s^=b;out.push(ix(b));}
  return out;
}
function permute(perm) {
  const tr=[];
  for(let q=0;q<Math.ceil(perm.length/8);q++) {
    const t=new Uint32Array(256);
    for(let i=1;i<256;i++) {
      const b=i&-i, pos=8*q+ix(b);
      t[i]=t[i^b]|(pos<perm.length?1<<perm[pos]:0);
    }
    tr.push(t);
  }
  return x=>tr[0][x&255]|tr[1][(x>>>8)&255]|(tr[2]?tr[2][(x>>>16)&255]:0);
}
class Search {
 constructor(k,seconds) {
  if(k<6||k>8)throw Error("width must be 6..8");
  this.k=k;this.v=2*k;this.m=3*k-2;this.sv=1<<this.v;this.se=1<<this.m;
  this.time=Date.now()+seconds*1000;this.work=0;this.hits=0;this.smallCalls=0;
  this.edges=[];this.inc=new Uint32Array(this.v);
  for(let j=0;j<k;j++)this.edges.push([2*j,2*j+1]);
  for(let j=0;j<k-1;j++)for(let s=0;s<2;s++)this.edges.push([2*j+s,2*j+s+2]);
  this.ev=this.edges.map(([a,b],j)=>{this.inc[a]|=1<<j;this.inc[b]|=1<<j;return(1<<a)|(1<<b);});
  this.touch=new Uint32Array(this.sv);this.inside=new Uint32Array(this.sv);
  for(let i=1;i<this.sv;i++) {
    const b=i&-i,v=ix(b),last=i^b;
    this.touch[i]=this.touch[last]|this.inc[v];
    this.inside[i]=this.inside[last]|(this.touch[last]&this.inc[v]);
  }
  this.ends=new Uint16Array(this.se);this.multi=new Uint16Array(this.se);
  this.match=new Uint8Array(this.se);
  this.sym=[];
  for(const [rev,side] of [[false,true],[true,false],[true,true]]) {
    const vv=Array.from({length:this.v},(_,i)=>2*(rev?k-1-(i>>1):i>>1)+((i&1)^Number(side)));
    const ee=this.edges.map(([a,b])=>this.ev.indexOf((1<<vv[a])|(1<<vv[b])));
    this.sym.push([permute(ee),permute(vv)]);
  }
  let fullBytes=0,orbitBytes=0;
  for(let i=1;i<this.se;i++) {
    const b=i&-i,j=ix(b),last=i^b,ev=this.ev[j];
    this.ends[i]=this.ends[last]|ev;this.multi[i]=this.multi[last]|(this.ends[last]&ev);
    this.match[i]=Math.max(this.match[last],1+this.match[i&~this.touch[ev]]);
    const count=2**pop(this.multi[i]);fullBytes+=count;
    if(!(i&this.inside[this.ends[i]^this.multi[i]])&&!this.sym.some(([e])=>e(i)<i))orbitBytes+=count;
  }
  this.space={uncompressedMemoBytes:1+fullBytes,orbitSlotsNoIsolated:orbitBytes};
  this.small=null;
  const capacity=1<<20;
  this.keys=new Float64Array(capacity);
  this.lo=new Uint8Array(capacity);this.hi=new Uint8Array(capacity);
  this.mask=capacity-1;this.progress=[];
 }
 canonical(e,p) {
  let out=e*this.sv+p;
  for(const [re,rp] of this.sym) out=Math.min(out,re(e)*this.sv+rp(p));
  return out;
 }
 hash(code) {
  const e=Math.floor(code/this.sv),p=code%this.sv;
  let x=Math.imul(e,0x9e3779b1)^Math.imul(p,0x85ebca6b);
  x=Math.imul(x^(x>>>16),0x7feb352d);
  return (x^(x>>>15))&this.mask;
 }
 cheap(e,p) {
  const n=pop(e)+pop(p);
  for(let i=0;i<this.v;i++) {
    let a=e&this.inc[i],hits=0;
    while(a) {const b=a&-a;a^=b;if((this.ev[ix(b)]^(1<<i))&p)hits++;}
    if(hits>=2) return n;
  }
  return n-1;
 }
 smallBound(e,p) {
  const s=this.ends[e],lo=ix(s&-s)>>1,hi=ix(s)>>1;
  if(hi-lo>=6)return -1;
  const r=(e&((1<<this.k)-1))>>>lo, rail=(e>>>this.k)>>>(2*lo);
  if(this.small===null) {
    const {Ladder}=require(process.env.LADDER6_SOLVER||"../lower");
    this.small=new Ladder(6);
  }
  this.smallCalls++;
  return this.small.bound(r|(rail<<6),p>>>(2*lo));
 }
 descriptor(e,p) {
  if(!e)return {code:0,lo:0,hi:0,off:0};
  const code=this.canonical(e,p),slot=this.hash(code);
  let lo=this.cheap(e,p), hi=pop(e)+pop(p)-1+pop(e)-this.match[e];
  if(this.keys[slot]===code) {lo=Math.max(lo,this.lo[slot]);hi=Math.min(hi,this.hi[slot]);}
  else {
    const small=this.smallBound(e,p);
    // This is the settled search-rule bound used as a leaf. It is not an
    // upper bound on true circuit size; "hi" only caps this proof search.
    if(small>=0) {lo=hi=small;this.keys[slot]=code;this.lo[slot]=lo;this.hi[slot]=hi;}
  }
  return {code,lo,hi,off:0};
 }
 child(e,p,x,t) {
  let live=this.ends[e];
  if(x<this.v) {if(t)live&=~(1<<x);else p&=~(1<<x);}
  else {const j=x-this.v;if(t)live&=~this.ev[j];else e&=~(1<<j);}
  if(live&~p&~this.ends[e]) return {code:0,lo:0,hi:0,off:0,sE:0,sP:0};
  let forced=live&~p&~this.multi[e];
  while(forced) {
    const b=forced&-forced;forced^=b;
    if(live&b)live&=~(this.ev[ix(this.inc[ix(b)]&e)]^b);
  }
  const sP=p&live,sE=e&this.touch[live],n=pop(sP)+pop(sE),shared=e&this.inside[live];
  const ce=shared&~this.inside[this.ends[shared]^this.multi[shared]];
  if(!ce)return {code:0,lo:Math.max(0,n-1),hi:Math.max(0,n-1),off:0,sE,sP};
  const cp=(sP|this.ends[sE^shared])&this.ends[ce];
  const a=this.descriptor(ce,cp),off=n-pop(cp)-pop(ce);
  a.off=off;a.lo+=off;a.hi+=off;a.sE=sE;a.sP=sP;return a;
 }
 facts(e,p) {
  const vars=indices(p).concat(indices(e).map(j=>this.v+j)),children=[];
  for(const x of vars)for(const s of [0,1])children[2*x+s]=this.child(e,p,x,s);
  return {vars,children};
 }
 remember(code,t,ok) {
   const i=this.hash(code);
   if(this.keys[i]!==code) {this.keys[i]=code;this.lo[i]=0;this.hi[i]=255;}
   if(ok)this.lo[i]=Math.max(this.lo[i],t);
   else this.hi[i]=Math.min(this.hi[i],t-1);
 }
 need(ch,t) {
  if(ch.lo>=t)return true;
  if(ch.hi<t)return false;
  const ok=this.query(ch.code,t-ch.off);
  if(ok)ch.lo=Math.max(ch.lo,t);else ch.hi=Math.min(ch.hi,t-1);
  return ok;
 }
 query(code,target,report=false) {
  const e=Math.floor(code/this.sv),p=code%this.sv,slot=this.hash(code);
  if(!report&&this.keys[slot]===code) {
   if(this.lo[slot]>=target){this.hits++;return true;}
   if(this.hi[slot]<target){this.hits++;return false;}
  }
  if((++this.work%256)===0&&Date.now()>this.time)throw Error("time limit");
  const {vars,children:ch}=this.facts(e,p);
  const survives=(q,z)=>z<this.v?Boolean(q.sP&(1<<z)):Boolean(q.sE&(1<<(z-this.v)));
  const ordinary=[];
  for(const x of vars) {
    const a=ch[2*x],b=ch[2*x+1];
    if(Math.max(a.lo,b.lo)+1>=target||Math.min(a.lo,b.lo)+2>=target) {
      this.remember(code,target,true);return true;
    }
    if(a.hi+1>=target)ordinary.push([[a,target-1]]);
    if(b.hi+1>=target)ordinary.push([[b,target-1]]);
    if(Math.min(a.hi,b.hi)+2>=target)ordinary.push([[a,target-2],[b,target-2]]);
  }
  const weight=(a,t)=>5*(t-a.lo)-2*(a.hi-t);
  const ow=list=>list.reduce((s,[a,t])=>s+(a.lo>=t?0:Math.max(1,weight(a,t))),0);
  ordinary.sort((a,b)=>ow(a)-ow(b));
  // A generic restriction can often bypass an expensive enumeration.
  for(const list of ordinary) {
   if(list.every(([a,t])=>this.need(a,t))) {this.remember(code,target,true);return true;}
  }
  for(let i=0;i<vars.length;i++)for(let j=0;j<i;j++) {
   const x=vars[i],y=vars[j];
   for(let ax=0;ax<2;ax++)for(let ay=0;ay<2;ay++) {
    const dx=1+Number(survives(ch[2*y+ay],x)),dy=1+Number(survives(ch[2*x+ax],y));
    const opts=[[ch[2*x+ax],target-dx-1],[ch[2*x+1-ax],target-dx],
                [ch[2*y+ay],target-dy-1],[ch[2*y+1-ay],target-dy]];
    if(opts.some(([a,t])=>a.lo>=t))continue;
    opts.sort(([a,t],[b,u])=>weight(a,t)-weight(b,u));
    if(!opts.some(([a,t])=>this.need(a,t))) {this.remember(code,target,false);return false;}
   }
   if(report)this.progress.push([x,y]);
  }
  this.remember(code,target,true);return true;
 }
}
if(require.main===module) {
 const [k,target,seconds,which]=process.argv.slice(2).map(Number);
 const start=Date.now(),s=new Search(k,seconds||60),e=s.se-1,p=s.sv-1;
 console.log(JSON.stringify({width:k,space:s.space,initSeconds:(Date.now()-start)/1000}));
 let result;
 try {
   if(Number.isInteger(which)) {const ch=s.child(e,p,which>>1,which&1);result=s.need(ch,target);}
   else result=s.query(s.canonical(e,p),target,true);
 }catch(err){if(err.message!=="time limit")throw err;result="incomplete";}
 console.log(JSON.stringify({k,target,which,result,queries:s.work,hits:s.hits,smallQueries:s.smallCalls,
    rootPairsCompleted:s.progress.length,rssMiB:Math.ceil(process.memoryUsage().rss/1048576),
    seconds:(Date.now()-start)/1000}));
}
module.exports={Search};
