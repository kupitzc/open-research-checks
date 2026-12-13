/* Search for a stronger uniform extension bound. Prefix signals A,B are
 * kept symbolic. Every charged pin must be essential with A=B=0, a
 * realizable setting after all preceding vertices take private coverage.
 * Only successful branches count; failure to find a better bound is
 * evidence about this search, not an upper bound on circuit size.
 */
"use strict";
const fs = require("node:fs");
const width = Number(process.argv[2] || 3);
if (!Number.isInteger(width) || width<2 || width>4) throw Error("Use 2 to 4 local columns");
const local = 5*width-2, A=1<<local, B=A<<1, rung=1<<(2*width);
const mask=A-1, failed=-100, memo=new Map();
const budget=1000000;
function norm(rows) {
  const unique=[...new Set(rows)].sort((a,b)=>a-b);
  return unique.filter((r,i)=>!unique.some((s,j)=>i!==j && (s&r)===s));
}
function core(rows) {
  const left=rows.find(r=>r&A),right=rows.find(r=>r&B);
  return left && right && (left & right & rung) && (left & mask & ~rung) && (right & mask & ~rung);
}
function solve(rows,decision) {
  if (!core(rows)) return failed;
  const key=rows.join(",");
  if (!decision && memo.has(key)) return memo.get(key);
  if(memo.size>budget) throw Error("state limit");
  // Each local wire in the minimal zero-prefix CNF is essential even with
  // both incoming rails zero. All earlier vertices can still be covered.
  const onZero=norm(rows.map(r=>r&mask));
  let live=0;
  for (const r of onZero) live |= r;
  const left=rows.find(r=>r&A)&mask,right=rows.find(r=>r&B)&mask;
  let best=failed, choice=null;
  const privL=left&~rung,privR=right&~rung;
  if (rows.length===2 && !(privL&(privL-1)) && !(privR&(privR-1)) && !(privL&privR)) {
    best=0;choice={leaf:[privL,privR,rung]};
  } else {
    for(let m=live&~rung;m;m &= m-1) {
      const x=m&-m;
      const kids=[norm(rows.map(r=>r&~x)),rows.filter(r=>!(r&x))];
      const costs=kids.map(child=>solve(child,null));
      for (let b=0;b<2;b++) if(costs[b]>=0 && 1+costs[b]>best) {
        best=costs[b]+1;choice={x,branches:[b],kids};
      }
      if(Math.min(...costs)>=0 && Math.min(...costs)+2>best) {
        best=2+Math.min(...costs);choice={x,branches:[0,1],kids};
      }
    }
  }
  memo.set(key,best);
  if (decision && choice) {
    if ('leaf' in choice) decision.leaf=choice.leaf;
    else {
      decision.x=choice.x;decision.children={};
      for(const b of choice.branches) {
        const child={};
        solve(choice.kids[b],child);
        decision.children[b]=child;
      }
    }
  }
  return best;
}
const rows=Array.from({length:2*width},(_,v)=>1<<v);
rows[0]|=A;rows[1]|=B;
for(let i=0;i<width;i++) for(let s=0;s<2;s++) rows[2*i+s]|=1<<(2*width+i);
for(let i=0;i<2*width-2;i++) {const x=1<<(3*width+i);rows[i]|=x;rows[i+2]|=x;}
const start=Date.now(),tree={};
const increment=solve(norm(rows),tree);
console.log(JSON.stringify({added:width-1,increment,states:memo.size,seconds:(Date.now()-start)/1000}));
if(process.argv[3]) fs.writeFileSync(process.argv[3],JSON.stringify({width,increment,tree}));
