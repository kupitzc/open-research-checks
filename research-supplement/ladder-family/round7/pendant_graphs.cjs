/* Exact comparisons wherever the computed signed lower bound meets the
 * matching upper construction. Count labeled tests, with the attachment
 * vertex specified. Restrict to connected graphs of max degree three. */
"use strict";
const {keyOf,evaluate}=require("./independent.cjs");
function matching(edges) {
  function extend(start,used) {
    let best=0;
    for(let i=start;i<edges.length;i++) if(!(used&edges[i]))
      best=Math.max(best,1+extend(i+1,used|edges[i]));
    return best;
  }
  return extend(0,0);
}
function bounds(n,edges) {
  const cols=Array.from({length:n},(_,v)=>1<<v).concat(edges);
  return [evaluate(keyOf(cols),null),n+2*edges.length-matching(edges)-1];
}
function test(n) {
  const possible=[];
  for(let v=0;v<n;v++) for(let w=0;w<v;w++) possible.push((1<<v)|(1<<w));
  const tally={}, unresolved={}, examples={};
  let graphs=0, rooted=0;
  for(let mask=0;mask<2**possible.length;mask++) {
    const edges=possible.filter((_,i)=>mask&(1<<i));
    const degrees=Array.from({length:n},(_,v)=>edges.filter(edge=>edge&(1<<v)).length);
    if(Math.min(...degrees)<1 || Math.max(...degrees)>3) continue;
    let connected=1;
    for(let pass=1;pass<n;pass++) for(const e of edges) if(e & connected) connected|=e;
    if(connected!==(1<<n)-1) continue;
    const perfect=2*matching(edges)===n?'perfect':'imperfect';
    const [lo,hi]=bounds(n,edges);
    if(lo>hi) throw Error("inconsistent base");
    graphs++;
    for(let v=0;v<n;v++) {
      if(degrees[v]>=3) continue;
      const [childLo,childHi]=bounds(n+1,[...edges,(1<<n)|(1<<v)]);
      if(childLo>childHi) throw Error("inconsistent extension");
      rooted++;
      const tag=perfect+" "+(childLo-hi)+".."+(childHi-lo);
      const table=(lo===hi && childLo===childHi)?tally:unresolved;
      table[tag]=(table[tag]||0)+1;
      if(!examples[tag]) examples[tag]={n,edges,v,lo,hi,childLo,childHi};
    }
  }
  return {n,graphs,rooted,exact:tally,unresolved,examples};
}
module.exports={bounds,matching};
if(require.main===module) for(const n of [2,3,4,5,6]) console.log(JSON.stringify(test(n)));
