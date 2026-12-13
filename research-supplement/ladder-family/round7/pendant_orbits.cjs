/* Grow connected simple graphs of maximum degree three. Each connected
 * graph has a non-cut vertex, so adjoining one vertex suffices. Compare
 * isomorphism classes exactly, including the site of the new pendant.
 * Color refinement only limits the permutations that must be enumerated.
 */
"use strict";
const {bounds,matching}=require("./pendant_graphs.cjs");
function canonical(adj,root=-1) {
  const n=adj.length;
  let colors=adj.map((v,i)=>Number(i===root));
  for(let pass=0;pass<n;pass++){
    const tags=adj.map((m,i)=>{
      const neighbors=[];
      for(let j=0;j<n;j++) if(m&(1<<j)) neighbors.push(colors[j]);
      return colors[i]+":"+neighbors.sort((a,b)=>a-b).join(",");
    });
    const types=[...new Set(tags)].sort();
    const refined=tags.map(t=>types.indexOf(t));
    const stable=types.length===new Set(colors).size;
    colors=refined;
    if(stable) break;
  }
  const order=Array.from({length:n},(_,v)=>v).sort((a,b)=>colors[a]-colors[b]);
  let best=Infinity;
  function visit(pos,code) {
    if (pos===n) {best=Math.min(best,code);return;}
    const color=colors[order[pos]];
    for(let j=pos;j<n&&colors[order[j]]===color;j++) {
      [order[pos],order[j]]=[order[j],order[pos]];
      let next=code;
      for(let i=0;i<pos;i++) next=2*next+Number(Boolean(adj[order[pos]]&(1<<order[i])));
      visit(pos+1,next);
      [order[pos],order[j]]=[order[j],order[pos]];
    }
  }
  visit(0,0);
  // The root's canonical position can be in a different block in another
  // graph, so the distinguished vertex is explicitly included in the key.
  return best+"/"+(root<0?"-":order.indexOf(root));
}
function edgesOf(adj) {
  const edges=[];
  for(let i=0;i<adj.length;i++) for(let j=0;j<i;j++)
    if(adj[i]&(1<<j)) edges.push((1<<i)|(1<<j));
  return edges;
}
const pop=x=>{let n=0;for(;x;x&=x-1)n++;return n;};
function grow(previous,n) {
  const result=new Map(),fresh=1<<(n-1);
  for(const adj of previous) {
    const allowed=adj.reduce((m,a,i)=>pop(a)<3?m|(1<<i):m,0);
    for(let m=allowed;m;m=(m-1)&allowed) {
      if(pop(m)>3) continue;
      const next=adj.map((a,i)=>m&(1<<i)?a|fresh:a).concat(m);
      const key=canonical(next);
      if(!result.has(key))result.set(key,next);
    }
  }
  return result.values();
}
const max=Number(process.argv[2]||8);
if(!Number.isInteger(max)||max<2||max>9)throw Error("Use 2 to 9 base vertices.");
let graphs=[[0]];
for(let n=2;n<=max;n++) {
  graphs=[...grow(graphs,n)];
  const tally={};
  for(const adj of graphs) {
    const edges=edgesOf(adj),[lo,hi]=bounds(n,edges),seen=new Set();
    if(lo>hi)throw Error("base bound exceeds witness");
    const status=2*matching(edges)===n?"perfect":"unmatched";
    for(let v=0;v<n;v++) {
      if(pop(adj[v])===3)continue;
      const rooted=canonical(adj,v);
      if(seen.has(rooted))continue;
      seen.add(rooted);
      const [a,b]=bounds(n+1,[...edges,(1<<n)|(1<<v)]);
      if(a>b)throw Error("pendant bound exceeds witness");
      const key=status+" "+(a-hi)+".."+(b-lo);
      tally[key]=(tally[key]||0)+1;
    }
  }
  console.log(JSON.stringify({vertices:n,unrootedGraphs:graphs.length,rootedComparisons:tally}));
}
