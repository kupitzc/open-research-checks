"use strict";
const ix=x=>31-Math.clz32(x);
const pop=x=>{x-=((x>>>1)&0x55555555);x=(x&0x33333333)+((x>>>2)&0x33333333);return (((x+(x>>>4))&0x0f0f0f0f)*0x01010101)>>>24;};
class Embeddings{
 constructor(s){this.s=s;this.cache=new Map();this.adj=new Uint16Array(16);this.eindex=new Int8Array(256).fill(-1);this.maps=[];
  for(const [j,[a,b]] of s.old.edges.entries()){this.adj[a]|=1<<b;this.adj[b]|=1<<a;this.eindex[16*a+b]=this.eindex[16*b+a]=j;}
  this.can=0;this.no=0;this.misses=0;
 }
 compute(e){
  const s=this.s,vs=s.geom(e).ends;if(pop(vs)>16)return null;
  for(const m of this.maps)if(!(e&~m.allowed))return m;
  const adj=new Uint32Array(18),possible=new Uint16Array(18);
  for(let q=e;q;q&=q-1){const [a,b]=s.edges[ix(q&-q)];adj[a]|=1<<b;adj[b]|=1<<a;}
  for(let m=vs;m;m&=m-1){const a=ix(m&-m);for(let j=0;j<16;j++)if(pop(adj[a])<=pop(this.adj[j]))possible[a]|=1<<j;}
  const assigned=new Int8Array(18).fill(-1);let visits=0;
  const rec=(left,free)=>{
   if(!left)return true;
   if(++visits>6000)return false;
   let pick=-1,domain=0,sml=99,rank=-1;
   for(let m=left;m;m&=m-1){const a=ix(m&-m);let d=possible[a]&free,nbr=adj[a]&~left;
    for(let z=nbr;z;z&=z-1)d&=this.adj[assigned[ix(z&-z)]];
    const size=pop(d),score=3*pop(nbr)+pop(adj[a]);if(!size)return false;
    if(size<sml||(size===sml&&score>rank)){pick=a;domain=d;sml=size;rank=score;}
   }
   for(let q=domain;q;q&=q-1){const b=q&-q;assigned[pick]=ix(b);if(rec(left^(1<<pick),free^b))return true;}
   assigned[pick]=-1;return false;
  };
  if(!rec(vs,65535))return null;
  const emap=new Int8Array(25).fill(-1);let allowed=0;
  for(const [j,[a,b]] of s.edges.entries()){if(assigned[a]<0||assigned[b]<0)continue;emap[j]=this.eindex[16*assigned[a]+assigned[b]];if(emap[j]>=0)allowed|=1<<j;}
  if(e&~allowed)throw Error("invalid embedding");
  const map={allowed,assigned,emap};this.maps.unshift(map);if(this.maps.length>180)this.maps.pop();return map;
 }
 lookup(e,p){
  if(pop(this.s.geom(e).ends)>16)return -1;
  let info=this.cache.get(e);
  if(info===undefined){const map=this.compute(e);if(map){let ee=0;for(let x=e;x;x&=x-1)ee|=1<<map.emap[ix(x&-x)];info={map,ee};}
   else info=null;if(this.cache.size>80000)this.cache.clear();this.cache.set(e,info);this.misses++;}
  if(!info){this.no++;return -1;}
  let pp=0;for(let x=p;x;x&=x-1)pp|=1<<info.map.assigned[ix(x&-x)];this.can++;
  return this.s.old.value(info.ee,pp);
 }
}
module.exports={Embeddings};
