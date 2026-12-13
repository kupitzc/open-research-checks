"use strict";
// Geometry-quotiented packed bottom-up demand search. Each canonical prime
// core uses four bits; no host-width packing of the 38 original terminals.
const {Search}=require("./search");
const bit=x=>31-Math.clz32(x);
function pop(x) {
 x-=((x>>>1)&0x55555555);x=(x&0x33333333)+((x>>>2)&0x33333333);
 return (((x+(x>>>4))&0x0f0f0f0f)*0x01010101)>>>24;
}
class Packed extends Search {
 constructor(k,sec) {
  super(k,sec);
  this.off=new Uint32Array(this.se);this.orientation=new Uint8Array(this.se);
  let count=0;
  for(let i=1;i<this.se;i++) {
   if(i&this.inside[this.ends[i]^this.multi[i]])continue;
   let minimum=i,o=1;
   for(let j=0;j<3;j++) {
    const t=this.sym[j][0](i);
    if(t<minimum){minimum=t;o=2<<j;}
    else if(t===minimum)o|=2<<j;
   }
   this.orientation[i]=o;
   if(minimum===i) {this.off[i]=count;count+=(1<<pop(this.multi[i]));}
   else this.off[i]=this.off[minimum];
  }
  this.memo=new Uint8Array(Math.ceil(count/2));this.visited=0;
  this.reportPairs=0;this.rootCofactors=[];this.rootHistogram={};
  this.bp=new Uint8Array(65536);this.pm=Array.from({length:3},()=>new Uint16Array(this.sv));
  for(let x=0;x<this.sv;x++)for(let j=0;j<3;j++)this.pm[j][x]=this.sym[j][1](x);
  for(let m=0;m<256;m++)for(let x=0;x<256;x++) {
   let p=0,n=0;
   for(let t=m;t;t&=t-1) {if(x&(t&-t))p|=1<<n;n++;}
   this.bp[256*m+x]=p;
  }
  this.frames=Array.from({length:this.v+this.m+1},()=>({
   xs:new Int8Array(this.v+this.m),cost:new Int8Array(2*(this.v+this.m)),
   es:new Uint32Array(2*(this.v+this.m)),ps:new Uint16Array(2*(this.v+this.m))
  }));
 }
 index(e,p) {
  const f=this.orientation[e];let m=this.multi[e],pp;
  if(f===1)pp=p;
  else {
   pp=f&1?p:65536;
   if(f&2){if(!(f&1))m=this.pm[0][this.multi[e]];pp=Math.min(pp,this.pm[0][p]);}
   if(f&4){if(!(f&3))m=this.pm[1][this.multi[e]];pp=Math.min(pp,this.pm[1][p]);}
   if(f&8){if(!(f&7))m=this.pm[2][this.multi[e]];pp=Math.min(pp,this.pm[2][p]);}
  }
  const low=m&255,hi=m>>>8;
  return this.off[e]+this.bp[low*256+(pp&255)]+(this.bp[hi*256+(pp>>>8)]<<pop(low));
 }
 childValue(e,p,x,t,f) {
  let live=this.ends[e];
  if(x<this.v) {if(t)live&=~(1<<x);else p&=~(1<<x);}
  else {const j=x-this.v;if(t)live&=~this.ev[j];else e&=~(1<<j);}
  const slot=2*x+t;
  if(live&~p&~this.ends[e]) {f.es[slot]=f.ps[slot]=0;return 0;}
  let forced=live&~p&~this.multi[e];
  while(forced) {
   const b=forced&-forced;forced^=b;
   if(live&b)live&=~(this.ev[bit(this.inc[bit(b)]&e)]^b);
  }
  const sP=p&live,sE=e&this.touch[live],n=pop(sP)+pop(sE),shared=e&this.inside[live];
  f.ps[slot]=sP;f.es[slot]=sE;
  const ce=shared&~this.inside[this.ends[shared]^this.multi[shared]];
  if(!ce)return Math.max(0,n-1);
  const cp=(sP|this.ends[sE^shared])&this.ends[ce];
  return n-pop(cp)-pop(ce)+this.value(ce,cp);
 }
 value(e,p,report=false) {
  const n=pop(e)+pop(p),upper=n-1+pop(e)-this.match[e],idx=this.index(e,p);
  const half=idx>>>1,shift=(idx&1)*4,existing=(this.memo[half]>>>shift)&15;
  if(existing&&!report)return upper+1-existing;
  if((++this.visited%32768)===0) {
   if(this.visited%16777216===0)console.error("cores",this.visited,"root cofactors settled",this.rootCofactors.length);
   if(Date.now()>this.time)throw Error("time limit");
  }
  const f=this.frames[n],cost=f.cost,ps=f.ps,es=f.es,xs=f.xs;
  let num=0,base=n-1;
  for(let left=p;left;left&=left-1)xs[num++]=bit(left&-left);
  for(let left=e;left;left&=left-1)xs[num++]=this.v+bit(left&-left);
  for(let i=0;i<n;i++) {
   const x=xs[i],a=this.childValue(e,p,x,0,f),b=this.childValue(e,p,x,1,f);
   cost[2*x]=a;cost[2*x+1]=b;
   base=Math.max(base,Math.max(a,b)+1,Math.min(a,b)+2);
   if(report)this.rootCofactors.push([x,a,b]);
   if(base===upper&&!report)break;
  }
  if(base<upper||report) {
   let first=127;
   outer:for(let i=0;i<n;i++) {
    const x=xs[i],mx=1<<(x<this.v?x:x-this.v),sx=x<this.v?ps:es;
    for(let j=0;j<i;j++) {
     const y=xs[j],my=1<<(y<this.v?y:y-this.v),sy=y<this.v?ps:es;
     for(let a=0;a<2;a++)for(let b=0;b<2;b++) {
      const dx=1+Number(Boolean(sx[2*y+b]&mx)),dy=1+Number(Boolean(sy[2*x+a]&my));
      const c=Math.max(cost[2*x+a]+dx+1,cost[2*x+1-a]+dx,cost[2*y+b]+dy+1,cost[2*y+1-b]+dy);
      first=Math.min(first,c);
      if(report){this.reportPairs++;this.rootHistogram[c]=(this.rootHistogram[c]||0)+1;}
      if(first<=base&&!report)break outer;
     }
    }
   }
   base=Math.max(base,first);
  }
  if(base===n-1)base=Math.max(base,this.cheap(e,p));
  const enc=upper-base+1;
  if(enc<1||enc>=16)throw Error("4-bit range failed: "+enc);
  this.memo[half]=(this.memo[half]&~(15<<shift))|(enc<<shift);return base;
 }
}
if(require.main===module) {
 const [k,sec]=process.argv.slice(2,4).map(Number);
 const start=Date.now(),s=new Packed(k,sec||120);
 console.log(JSON.stringify({width:k,space:s.space,memoBytes:s.memo.length,init:(Date.now()-start)/1000}));
 let result;
 try{result=s.value(s.se-1,s.sv-1,true);}catch(e){if(e.message!=="time limit")throw e;result="incomplete";}
 console.log(JSON.stringify({k,result,visited:s.visited,rootCofactors:s.rootCofactors,signedCases:s.reportPairs,histogram:s.rootHistogram,
  rssMiB:Math.ceil(process.memoryUsage().rss/1048576),sec:(Date.now()-start)/1000}));
 if(typeof result==="number"&&process.argv[4]) {
  require("./packproof").save(s,result,process.argv[4]);
 }
}
module.exports={Packed};
