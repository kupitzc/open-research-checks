/* Independent gate-elimination replay for positive graph CNFs.
 * Each integer in rows is a clause (a set of input wires). Each cache key
 * explicitly lists the incidence columns after renumbering the clauses.
 * Refinement is only a cache optimization. No test of graph similarity is
 * used to infer equality of functions.
 */
"use strict";

const memo = new Map();
const rawToKey = new Map();
const countBits = x => {
  x -= (x >>> 1) & 0x55555555;
  x = (x & 0x33333333) + ((x >>> 2) & 0x33333333);
  return (((x + (x >>> 4)) & 0x0f0f0f0f) * 0x01010101) >>> 24;
};
const index = bit => 31 - Math.clz32(bit);

function minimal(rows) {
  return rows.filter((r, i) => !rows.some((s, j) => i !== j &&
    (s & r) === s && (s !== r || j < i)));
}

function support(rows) {
  let mask = 0;
  for (const row of rows) mask |= row;
  return mask;
}

function keyOf(cols) {
  const crude = String.fromCharCode(...cols);
  const known = rawToKey.get(crude);
  if (known !== undefined) return known;
  let rowMask = support(cols);
  const n = 32 - Math.clz32(rowMask);
  const adj = Array.from({length:n}, () => []);
  const single = Array(n).fill(0);
  for (const col of cols) {
    const a = col & -col, b = col ^ a;
    if (b === 0) single[index(a)] = 1;
    else { adj[index(a)].push(index(b)); adj[index(b)].push(index(a)); }
  }
  let colors = adj.map((neighbors,i) => single[i]*8 + neighbors.length);
  let ranks = new Set(colors).size;
  for (let pass=0;pass<n;pass++) {
    const labels = adj.map((neighbors,i) => {
      // With at most 12 vertices and degree three, base 16 is sufficient.
      const sorted = neighbors.map(j=>colors[j]+1).sort((a,b)=>a-b);
      let code = colors[i] + 1;
      for (let t=0;t<3;t++) code = 16*code + (sorted[t] || 0);
      return code;
    });
    const distinct = [...new Set(labels)].sort((a,b)=>a-b);
    colors = labels.map(label => distinct.indexOf(label));
    if (distinct.length === ranks) break;
    ranks = distinct.length;
  }
  const order = colors.map((v,i)=>i).sort((a,b)=>colors[a]-colors[b] || a-b);
  const place = Array(n);
  order.forEach((v,i)=>{place[v] = 1<<i;});
  const canonical = cols.map(col=>{
    const a = col & -col, b = col ^ a;
    return place[index(a)] | (b ? place[index(b)] : 0);
  }).sort((a,b)=>a-b);
  const key = String.fromCharCode(...canonical);
  if (rawToKey.size >= 180000) rawToKey.clear();
  rawToKey.set(crude,key);
  return key;
}

function value(rows, stats) {
  if (!rows.length || rows.includes(0)) return 0;
  const inputMask = support(rows);
  const nInputs = countBits(inputMask);
  if (rows.length === 1) return nInputs-1;
  // After absorption each singleton clause is a disjoint required variable.
  // Pinning such variables true costs at least one gate each when a
  // nonconstant component survives.
  const mixed = rows.filter(row => (row & (row-1)) !== 0);
  if (!mixed.length) return nInputs-1;
  const peeled = rows.length-mixed.length;
  const n = nInputs-peeled, cols = [];
  for (let mask=support(mixed);mask;mask &= mask-1) {
    const x = mask & -mask;
    let c=0;
    for (let i=0;i<mixed.length;i++) if (mixed[i]&x) c |= 1<<i;
    cols.push(c);
  }
  // Twins enter through an OR. Fixing the redundant copies false leaves one
  // essential representative and removes at least one gate per pin.
  const unique = [...new Set(cols)].sort((a,b)=>a-b);
  const credit = peeled + n - unique.length;
  return credit + evaluate(keyOf(unique), stats);
}

function containsPath(adj,n) {
  for (let i=0;i<n;i++) {
    for (let m=adj[i];m;m &= m-1) {
      const j=index(m&-m);
      const left=adj[i] & ~(adj[j] | (1<<j)), right=adj[j] & ~(adj[i] | (1<<i));
      for (let a=left;a;a&=a-1) if (right & ~adj[index(a&-a)]) return true;
    }
  }
  return false;
}

function evaluate(key, stats) {
  if (!stats && memo.has(key)) return memo.get(key);
  const cols = Array.from(key, c=>c.charCodeAt(0));
  const n = cols.length;
  if (n<=2) return Math.max(n-1,0);
  const rows=Array(32-Math.clz32(support(cols))).fill(0);
  for (let j=0;j<n;j++) for (let m=cols[j];m;m &= m-1) rows[index(m&-m)] |= 1<<j;
  const adj=cols.map((col,i)=>{
    let mask=0;
    for (let m=col;m;m&=m-1) mask |= rows[index(m&-m)];
    return mask ^ (1<<i);
  });
  let base=n-1+Number(containsPath(adj,n));
  const cost=[[],[]], live=[[],[]];
  for (let i=0;i<n;i++) {
    const x=1<<i;
    const kids=[minimal(rows.map(r=>r&~x)),rows.filter(r=>!(r&x))];
    for (let v=0;v<2;v++) {
      live[v][i]=support(kids[v]);
      cost[v][i]=value(kids[v], null);
    }
    base=Math.max(base,1+cost[0][i],1+cost[1][i],2+Math.min(cost[0][i],cost[1][i]));
  }
  let best=Infinity;
  for (let x=0;x<n;x++) for (let y=x+1;y<n;y++) {
    for (let cx=0;cx<2;cx++) for(let cy=0;cy<2;cy++) {
      const dx=1+Number(Boolean(live[cy][y] & (1<<x)));
      const dy=1+Number(Boolean(live[cx][x] & (1<<y)));
      const guarantee=Math.max(cost[cx][x]+dx+1,cost[1-cx][x]+dx,
                               cost[cy][y]+dy+1,cost[1-cy][y]+dy);
      if (stats) stats.hist[guarantee]=(stats.hist[guarantee]||0)+1;
      if (!stats && guarantee<=base) { memo.set(key,base); return base; }
      best=Math.min(best,guarantee);
    }
  }
  if (stats) {
    stats.simpleBase=base;
    stats.columns=cols;
    stats.zero=cost[0];
    stats.one=cost[1];
  }
  const answer=Math.max(best,base);
  memo.set(key,answer);
  return answer;
}

function ladder(k) {
  const cols=[];
  for(let v=0;v<2*k;v++) cols.push(1<<v);
  for(let i=0;i<k;i++) cols.push((1<<i)|(1<<(i+k)));
  for(let i=0;i<2*k-1;i++) if(i!==k-1) cols.push((1<<i)|(1<<(i+1)));
  return cols;
}

module.exports = { keyOf, evaluate };

if(require.main===module) {
  const counts=process.argv.slice(2).map(Number);
  for (const k of counts.length?counts:[2,3,4,5,6]) {
    if (!Number.isInteger(k)||k<2||k>6) throw Error("This bit-mask implementation supports two to six rungs.");
    const stats={hist:{}}, started=Date.now();
    const bound=evaluate(keyOf(ladder(k)),stats);
    if (Object.values(stats.hist).reduce((a,b)=>a+b,0)!==2*(5*k-2)*(5*k-3))
      throw Error("Incomplete signed first-gate cover");
    if (bound !== 7*k-5) throw Error("Lower bound did not meet the stated construction");
    console.log(JSON.stringify({rungs:k,bound,states:memo.size,seconds:(Date.now()-started)/1000,...stats}));
  }
}
