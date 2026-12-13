"use strict";
// Read the native D(7) nibble index and translate explicitly from full width-nine coordinates.
const fs=require("node:fs"), ix=x=>31-Math.clz32(x);
const pop=x=>{x-=((x>>>1)&0x55555555);x=(x&0x33333333)+((x>>>2)&0x33333333);return (((x+(x>>>4))&0x0f0f0f0f)*0x01010101)>>>24;};
class DoubleTable {
 constructor(s,filename){
  const k=7,V=16,E=21,M=1<<21,S=65536,edge=[],pair=[];
  for(let i=0;i<7;i++)pair.push([2*i,2*i+1]);for(let i=0;i<6;i++)for(let z=0;z<2;z++)pair.push([2*i+z,2*i+2+z]);
  pair.push([0,14],[12,15]);for(const [a,b] of pair)edge.push((1<<a)|(1<<b));
  const inc=new Uint32Array(V);for(let j=0;j<E;j++)for(const v of pair[j])inc[v]|=1<<j;
  const touch=new Uint32Array(S),inside=new Uint32Array(S),revP=new Uint16Array(S);
  const rv=v=>v>=14?29-v:2*(6-(v>>1))+(v&1);
  for(let i=1;i<S;i++){const a=i&(i-1),v=ix(i&-i);touch[i]=touch[a]|inc[v];inside[i]=inside[a]|(touch[a]&inc[v]);revP[i]=revP[a]|(1<<rv(v));}
  this.revP=revP;
  const revBit=edge.map(v=>edge.indexOf(revP[v]));
  const ends=new Uint16Array(M),multi=new Uint16Array(M),revE=new Uint32Array(M);
  this.off=new Uint32Array(M);this.match=new Uint8Array(M);this.ori=new Uint8Array(M);this.opt=new Uint16Array(M);
  let slots=0;
  for(let i=1;i<M;i++){const last=i&(i-1),j=ix(i&-i),w=edge[j];ends[i]=ends[last]|w;multi[i]=multi[last]|(ends[last]&w);
   revE[i]=revE[last]|(1<<revBit[j]);this.match[i]=Math.max(this.match[last],1+this.match[i&~touch[w]]);
   if((i>>>19)!==3||(i&inside[ends[i]^multi[i]]))continue;
   const r=revE[i],m=Math.min(i,r);this.opt[i]=multi[m];this.ori[i]=(i===m?1:0)|(r===m?2:0);
   if(m===i){this.off[i]=slots;slots+=1<<pop(multi[i]);}else this.off[i]=this.off[m];
  }
  this.memo=fs.readFileSync(filename);if(this.memo.length!==Math.ceil(slots/2))throw Error("D memo size");
  this.maps=[];
  for(const side of [0,1]){
   const vm=Array(18).fill(-1),em=Array(25).fill(-1);vm[side]=14;vm[16+side]=15;
   for(let i=2;i<16;i++)vm[i]=(i-2)^side;
   let allowed=0;
   for(const [j,[a,b]] of s.edges.entries())if(vm[a]>=0&&vm[b]>=0){
    const h=edge.indexOf((1<<vm[a])|(1<<vm[b]));if(h>=0){em[j]=h;allowed|=1<<j;}
   }
   this.maps.push({vm,em,allowed});
  }
 }
 direct(e,p){
  if((e>>>19)!==3||!this.ori[e])return -1;
  const ori=this.ori[e],v=ori===1?p:ori===2?this.revP[p]:Math.min(p,this.revP[p]);let rank=0,i=0;
  for(let m=this.opt[e];m;m&=m-1){if(v&(m&-m))rank|=1<<i;i++;}
  const sub=this.off[e]+rank,nib=(this.memo[sub>>>1]>>>((sub&1)*4))&15;
  return nib?pop(p)+2*pop(e)-this.match[e]-nib:-1;
 }
 lookup(e,p){for(const {vm,em,allowed} of this.maps)if(!(e&~allowed)){
   let ee=0,pp=0;for(let x=e;x;x&=x-1)ee|=1<<em[ix(x&-x)];
   for(let x=p;x;x&=x-1)pp|=1<<vm[ix(x&-x)];return this.direct(ee,pp);
  }return -1;}
}
module.exports={DoubleTable};
