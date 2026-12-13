"use strict";
// Nine-column graph states; values fitting in eight columns use the old
// packed recurrence. Every output declaration is replayed on nine columns.
const fs=require("node:fs"),path=require("node:path");
const prior=process.env.R34_DYADIC||path.join(__dirname,"round7");
const {Packed}=require(path.join(prior,"packed.js"));
const ix=x=>31-Math.clz32(x);
function pop(x){x-=((x>>>1)&0x55555555);x=(x&0x33333333)+((x>>>2)&0x33333333);return (((x+(x>>>4))&0xf0f0f0f)*0x01010101)>>>24;}
function bits(x){const out=[];while(x){const b=x&-x;x^=b;out.push(ix(b));}return out;}
class Nine{
 constructor(memo,sec=600){
  this.k=9;this.v=18;this.m=25;this.sv=1<<18;this.se=1<<25;this.time=Date.now()+sec*1000;
  this.old=new Packed(8,3600);
  const h=fs.openSync(memo,"r");if(fs.fstatSync(h).size!==this.old.memo.length)throw Error("memo length");
  try{let i=0;while(i<this.old.memo.length){const n=fs.readSync(h,this.old.memo,i,this.old.memo.length-i,i);if(!n)throw Error("EOF");i+=n;}}finally{fs.closeSync(h);}
  const edges=[];for(let i=0;i<9;i++)edges.push([2*i,2*i+1]);
  for(let i=0;i<8;i++)for(const s of [0,1])edges.push([2*i+s,2*i+2+s]);
  this.edges=edges;this.inc=new Uint32Array(18);
  this.ev=edges.map(([a,b],i)=>{this.inc[a]|=1<<i;this.inc[b]|=1<<i;return (1<<a)|(1<<b);});
  this.inside=new Uint32Array(this.sv);this.touch=new Uint32Array(this.sv);
  for(let i=1;i<this.sv;i++){const last=i&(i-1),inc=this.inc[ix(i&-i)];this.inside[i]=this.inside[last]|(this.touch[last]&inc);this.touch[i]=this.touch[last]|inc;}
  this.et=[];this.pt=[];
  for(const [rev,flip] of [[0,1],[1,0],[1,1]]){
   const tr=v=>2*(rev?8-(v>>1):v>>1)+((v&1)^flip);
   const make=map=>Array.from({length:4},(_,k)=>{const t=new Uint32Array(256);for(let i=1;i<256;i++){const b=i&-i,j=8*k+ix(b);t[i]=t[i^b]|(j<map.length?1<<map[j]:0);}return t;});
   this.et.push(make(edges.map(([a,b])=>this.ev.indexOf((1<<tr(a))|(1<<tr(b))))));
   this.pt.push(make(Array.from({length:18},(_,v)=>tr(v))));
  }
  this.factsE=new Map();this.cache=new Map();this.queries=0;this.oracleHits=0;
  this.embedding=new (require("./embed").Embeddings)(this);
 }
 canonical(e,p){let c=e*this.sv+p;for(let j=0;j<3;j++){const a=this.et[j],b=this.pt[j];
  const ee=a[0][e&255]|a[1][(e>>>8)&255]|a[2][(e>>>16)&255]|a[3][e>>>24];
  const pp=b[0][p&255]|b[1][(p>>>8)&255]|b[2][p>>>16];c=Math.min(c,ee*this.sv+pp);}return c;}
 geom(e){let a=this.factsE.get(e);if(a)return a;let ends=0,multi=0;
  for(let m=e;m;m&=m-1){const v=this.ev[ix(m&-m)];multi|=ends&v;ends|=v;}
  a={ends,multi};if(this.factsE.size>80000)this.factsE.clear();this.factsE.set(e,a);return a;}
 matching(e){const g=this.geom(e);if(g.matching!==undefined)return g.matching;
  const mate=new Int8Array(18).fill(-1);let count=0,seen=0;
  const aug=v=>{for(let m=e&this.inc[v];m;m&=m-1){const w=ix(this.ev[ix(m&-m)]^(1<<v));if(seen&(1<<w))continue;
    seen|=1<<w;if(mate[w]<0||aug(mate[w])){mate[w]=v;return true;}}return false;};
  for(let v=0;v<18;v++)if(((v&1)^((v>>1)&1))===0){seen=0;if(aug(v))count++;}g.matching=count;return count;}
 cheap(e,p){const n=pop(e)+pop(p);for(let i=0;i<18;i++){let hit=0;for(let m=e&this.inc[i];m;m&=m-1){if((this.ev[ix(m&-m)]^(1<<i))&p)hit++;}if(hit>=2)return n;}return n-1;}
 project(e,p){
  const vs=this.geom(e).ends;
  const crop=(ee,pp,start)=>this.old.value(((ee&511)>>>start)|(((ee>>>9)>>>(2*start))<<8),pp>>>(2*start));
  if(!(vs&3))return crop(e,p,1);
  if(!(vs&(3<<16)))return crop(e,p,0);
  for(const [end,dir,start] of [[0,1,1],[8,-1,0]]) {
   const pair=(vs>>>(2*end))&3;if(pair!==1&&pair!==2)continue;
   const s=pair-1,z=2*end+s,a=2*(end+dir)+s;
   const ez=e&this.inc[z];if(pop(ez)!==1||!(this.ev[ix(ez)]&(1<<a)))continue;
   for(const h of [a^1,a+2*dir]){
    if(vs&(1<<h))continue;
    const replace=this.inc[h]&this.inc[a];
    if(!replace)continue;
    const pp=(p&~(1<<z))|((p&(1<<z))?1<<h:0);
    return crop((e^ez)|replace,pp,start);
   }
  }
  return this.embedding.lookup(e,p);
 }
 raw(e,p,x,t){
  let live=this.geom(e).ends;
  if(x<18){if(t)live&=~(1<<x);else p&=~(1<<x);}
  else{const j=x-18;if(t)live&=~this.ev[j];else e&=~(1<<j);}
  const g=this.geom(e);
  if(live&~p&~g.ends)return {e:0,p:0,off:0,sP:0,sE:0};
  for(let f=live&~p&~g.multi;f;f&=f-1){const b=f&-f;if(live&b)live&=~(this.ev[ix(this.inc[ix(b)]&e)]^b);}
  const sP=p&live,sE=e&this.touch[live],shared=e&this.inside[live],gs=this.geom(shared);
  const ce=shared&~this.inside[gs.ends^gs.multi],n=pop(sP)+pop(sE);
  if(!ce)return {e:0,p:0,off:Math.max(0,n-1),sP,sE};
  const cp=(sP|this.geom(sE^shared).ends)&this.geom(ce).ends;
  return {e:ce,p:cp,off:n-pop(cp)-pop(ce),sP,sE};
 }
 anchor(e,p){
  let lo=this.cheap(e,p);const vs=this.geom(e).ends;
  for(const end of [0,8]) {
   const pair=(vs>>>(2*end))&3;if(pair!==1&&pair!==2)continue;
   const z=2*end+(pair-1),ej=e&this.inc[z];if(pop(ej)!==1)continue;
   for(const x of (p&(1<<z)?[z,18+ix(ej)]:[18+ix(ej)])){
    const vals=[0,1].map(t=>{const c=this.raw(e,p,x,t);if(!c.e)return c.off;
     const v=this.project(c.e,c.p);return v<0?-100:c.off+v;});
    lo=Math.max(lo,Math.max(...vals)+1,Math.min(...vals)+2);
   }
  }
  return lo;
 }
 bounds(e,p){
  const code=this.canonical(e,p),cached=this.cache.get(code);if(cached)return cached;
  const exact=this.project(e,p);
  let lo,hi;if(exact>=0){this.oracleHits++;return {code,lo:exact,hi:exact};}
  else {lo=this.anchor(e,p);hi=pop(p)+2*pop(e)-1-this.matching(e);}
  const r={code,lo,hi};if(this.cache.size<180000)this.cache.set(code,r);return r;
 }
 descriptor(e,p){return this.bounds(e,p);}
 child(e,p,x,t){const c=this.raw(e,p,x,t);if(!c.e)return {code:0,lo:c.off,hi:c.off,...c};
  const d=this.descriptor(c.e,c.p);return {code:d.code,lo:c.off+d.lo,hi:c.off+d.hi,...c};}
 facts(e,p){const vars=bits(p).concat(bits(e).map(j=>18+j)),children=[];
  for(const x of vars)for(const t of [0,1])children[2*x+t]=this.child(e,p,x,t);return {vars,children};}
 value(e,p){return this.bounds(e,p).lo;}
 need(c,t){if(c.lo>=t)return true;if(c.hi<t)return false;
  const ok=this.query(c.code,t-c.off);if(ok)c.lo=Math.max(c.lo,t);else c.hi=Math.min(c.hi,t-1);return ok;}
 query(code,t){
  const e=Math.floor(code/this.sv),p=code%this.sv,bound=this.bounds(e,p);if(bound.lo>=t)return true;if(bound.hi<t)return false;
  if(++this.queries%256===0&&Date.now()>this.time)throw Error("time limit");
  const {vars,children:h}=this.facts(e,p),opts=[];
  for(const x of vars){const a=h[2*x],b=h[2*x+1];
   if(Math.max(a.lo,b.lo)+1>=t||Math.min(a.lo,b.lo)+2>=t){bound.lo=t;return true;}
   if(a.hi>=t-1)opts.push([[a,t-1]]);if(b.hi>=t-1)opts.push([[b,t-1]]);
   if(Math.min(a.hi,b.hi)>=t-2)opts.push([[a,t-2],[b,t-2]]);
  }
  const cost=(c,t)=>c.lo>=t?0:4*(t-c.lo)+1+Math.max(0,t+1-c.hi);
  const score=lst=>lst.reduce((s,[c,d])=>s+cost(c,d),0);
  opts.sort((a,b)=>score(a)-score(b));
  for(const list of opts)if(list.every(([c,d])=>this.need(c,d))){bound.lo=t;return true;}
  const surv=(c,x)=>x<18?Boolean(c.sP&(1<<x)):Boolean(c.sE&(1<<(x-18)));
  for(let i=0;i<vars.length;i++)for(let j=0;j<i;j++){
   const x=vars[i],y=vars[j];
   for(let a=0;a<2;a++)for(let b=0;b<2;b++){
    const dx=1+Number(surv(h[2*y+b],x)),dy=1+Number(surv(h[2*x+a],y));
    const v=[[h[2*x+a],t-dx-1],[h[2*x+1-a],t-dx],[h[2*y+b],t-dy-1],[h[2*y+1-b],t-dy]];
    if(v.some(([c,d])=>c.lo>=d))continue;
    v.sort(([c,d],[u,w])=>cost(c,d)-cost(u,w));
    if(!v.some(([c,d])=>this.need(c,d))){bound.hi=t-1;return false;}
   }
  }
  bound.lo=t;return true;
 }
}
module.exports={Nine};
if(require.main===module){
 const [memo,sec]=process.argv.slice(2),s=new Nine(memo,Number(sec||120));
 const e=s.se-1-s.inc[0],p=s.sv-2,code=s.canonical(e,p),start=Date.now();
 console.log("initial",s.bounds(e,p));
 try{
  const result=s.query(code,54);console.log("pendant",result,s.bounds(e,p),"queries",s.queries,"states",s.cache.size,"sec",(Date.now()-start)/1000);
  if(result&&process.argv[4]){
   const {save}=require(path.join(prior,"packproof.js"));save(s,58,process.argv[4]);
  }
 }catch(err){console.log("stopped",err.message,"queries",s.queries,"states",s.cache.size,"geometry",s.factsE.size);if(err.message!=="time limit")throw err;}
}
