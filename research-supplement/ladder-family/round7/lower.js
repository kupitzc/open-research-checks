"use strict";
// Covered ladders, signed binary lower bounds. Node.js, no dependencies.
// Vertex numbers are 2*column+side. Edge numbers are rungs followed by rails.
class Ladder {
  constructor(k) {
    if (!Number.isInteger(k) || k < 2 || k > 6) throw new Error("width must be 2..6");
    this.k=k;
    this.V=2*k;
    this.edges=[];
    for (let j=0;j<k;j++) this.edges.push([2*j,2*j+1]);
    for (let j=0;j<k-1;j++) for (let s=0;s<2;s++) this.edges.push([2*j+s,2*j+2+s]);
    this.E=this.edges.length;
    this.inc=new Int32Array(this.V);
    this.edgeEnds=this.edges.map(([a,b],j)=>{
      this.inc[a]|=1<<j; this.inc[b]|=1<<j; return (1<<a)|(1<<b);
    });
    const m=1<<this.E, vsize=1<<this.V;
    this.pop=new Uint8Array(m);
    this.ends=new Uint16Array(m);
    this.multi=new Uint16Array(m);  // degree at least two
    this.isolated=new Uint16Array(m);  // edges in isolated two-vertex components
    this.matching=new Uint8Array(m);
    this.inside=new Uint16Array(vsize);
    this.touch=new Uint16Array(vsize);
    for (let v=0;v<vsize;v++) {
      for (let j=0;j<this.E;j++) {
        const hit=v&this.edgeEnds[j];
        if (hit) this.touch[v]|=1<<j;
        if (hit===this.edgeEnds[j]) this.inside[v]|=1<<j;
      }
    }
    this.offset=new Uint32Array(m+1);
    for (let e=0;e<m;e++) {
      if (e) {
        const bit=e&-e, j=indexOfBit(bit), rest=e^bit;
        this.pop[e]=this.pop[rest]+1;
        this.ends[e]=this.ends[rest]|this.edgeEnds[j];
        this.multi[e]=this.multi[rest]|(this.ends[rest]&this.edgeEnds[j]);
        this.isolated[e]=e & this.inside[this.ends[e]^this.multi[e]];
        this.matching[e]=Math.max(this.matching[rest],1+this.matching[e&~this.touch[this.edgeEnds[j]]]);
      }
      this.offset[e+1]=this.offset[e]+(1<<popSmall(this.multi[e]));
    }
    this.memo=new Uint8Array(this.offset[m]);  // 0 means unseen; nonempty cores cost >0
    this.compact=new Uint8Array(64*64);
    for (let mask=0;mask<64;mask++) for (let value=0;value<64;value++) {
      let packed=0, left=mask, shift=0;
      while (left) {
        const bit=left&-left; left^=bit;
        if (value&bit) packed|=1<<shift;
        shift++;
      }
      this.compact[mask*64+value]=packed;
    }
    this.symmetries=[];
    for (const [flip,swap] of [[false,true],[true,false],[true,true]]) {
      const f=Array.from({length:this.V},(_,i)=>2*(flip?k-1-(i>>1):i>>1)+((i&1)^Number(swap)));
      const eperm=this.edges.map(([a,b])=>this.edgeEnds.indexOf((1<<f[a])|(1<<f[b])));
      this.symmetries.push([permutationTable(eperm),permutationTable(f)]);
    }
    this.frames=Array.from({length:this.V+this.E+1},()=>({
      vars:new Int8Array(this.V+this.E), cost:new Int8Array(2*(this.V+this.E)),
      support:new Int32Array(2*(this.V+this.E)), adj:new Int32Array(this.V+this.E),
      clauses:new Int32Array(this.V)
    }));
    this.visited=0;
  }

  canonical(e,p) {
    let bestE=e,bestP=p;
    for (const [onEdges,onVertices] of this.symmetries) {
      const ee=onEdges[e], pp=onVertices[p];
      if (ee<bestE || (ee===bestE && pp<bestP)) {bestE=ee;bestP=pp;}
    }
    return (bestE<<this.V)|bestP;
  }

  key(e,p) {
    const code=this.canonical(e,p), bestE=code>>this.V, bestP=code&((1<<this.V)-1);
    const a=this.multi[bestE], lo=a&63, hi=a>>6;
    const rank=this.compact[lo*64+(bestP&63)]+(this.compact[hi*64+(bestP>>6)]<<this.pop[lo]);
    return this.offset[bestE]+rank;
  }

  // Restrict the parental diagram. Retain original input identities for the
  // survival test before identifying duplicate privates or removing factors.
  restriction(e,p,x,t,frame,details=null) {
    let live=this.ends[e];
    const slot=2*x+t;
    if (x<this.V) {
      if (t) live&=~(1<<x); else p&=~(1<<x);
    } else {
      const j=x-this.V;
      if (t) live&=~this.edgeEnds[j]; else e&=~(1<<j);
    }
    if (live&~p&~this.ends[e]) {
      frame.support[slot]=0; return 0;  // a clause became empty
    }
    let forced=live&~p&~this.multi[e];
    while (forced) {
      const bit=forced&-forced; forced^=bit;
      if (!(live&bit)) continue;
      const edge=this.inc[indexOfBit(bit)]&e;
      const other=this.edgeEnds[indexOfBit(edge)]^bit;
      live&=~other;  // a singleton edge clause subsumes its other endpoint
    }
    const rawP=p&live, rawE=e&this.touch[live];
    const rawN=this.pop[rawP]+this.pop[rawE];
    frame.support[slot]=rawP|(rawE<<this.V);
    const shared=e&this.inside[live];
    const coreE=shared&~this.isolated[shared];
    if (!coreE) return Math.max(0,rawN-1);  // a conjunction of read-once factors
    const coreP=(rawP|this.ends[rawE^shared])&this.ends[coreE];
    // Every lost essential terminal belongs to a duplicate-positive-OR class,
    // an isolated vertex clause, or an isolated one-edge read-once component.
    const offset=rawN-this.pop[coreP]-this.pop[coreE];
    if (details) {details.e=coreE;details.p=coreP;details.offset=offset;}
    return offset+this.bound(coreE,coreP);
  }

  inducedPath(e,p,f,n) {
    for (let v=0;v<this.V;v++) f.clauses[v]=((1<<v)&p)|((this.inc[v]&e)<<this.V);
    for (let i=0;i<n;i++) {
      const x=f.vars[i];
      if (x<this.V) f.adj[x]=f.clauses[x]^(1<<x);
      else {
        const [a,b]=this.edges[x-this.V];
        f.adj[x]=(f.clauses[a]|f.clauses[b])^(1<<x);
      }
    }
    for (let i=0;i<n;i++) {
      const b=f.vars[i];
      let middles=f.adj[b];
      while (middles) {
        const cb=middles&-middles, c=indexOfBit(cb); middles^=cb;
        if (c<b) continue;
        let left=f.adj[b]&~(f.adj[c]|cb);
        const right=f.adj[c]&~(f.adj[b]|(1<<b));
        while (left && right) {
          const ab=left&-left; left^=ab;
          if (right&~f.adj[indexOfBit(ab)]) return 1;
        }
      }
    }
    return 0;
  }

  bound(e,p,report=false) {
    const key=this.key(e,p), stored=this.memo[key];
    if (stored && !report) return stored;
    const n=this.pop[e]+this.pop[p], f=this.frames[n];
    let vars=p|(e<<this.V), count=0;
    while (vars) {const x=vars&-vars;vars^=x;f.vars[count++]=indexOfBit(x);}
    let base=n-1+this.inducedPath(e,p,f,n);
    const upper=n-1+this.pop[e]-this.matching[e]; // valid matching construction
    for (let i=0;i<n;i++) {
      const x=f.vars[i];
      const a=this.restriction(e,p,x,0,f), b=this.restriction(e,p,x,1,f);
      f.cost[2*x]=a; f.cost[2*x+1]=b;
      base=Math.max(base,1+Math.max(a,b),2+Math.min(a,b));
      if (base>=upper && !report) break;
    }
    let first=Infinity;
    const hist={};
    if (base<upper || report) {
      outer: for (let i=0;i<n;i++) for (let j=0;j<i;j++) {
        const x=f.vars[i], y=f.vars[j];
        for (let cx=0;cx<2;cx++) for (let cy=0;cy<2;cy++) {
          const dx=1+Number(Boolean(f.support[2*y+cy]&(1<<x)));
          const dy=1+Number(Boolean(f.support[2*x+cx]&(1<<y)));
          const value=Math.max(f.cost[2*x+cx]+dx+1, f.cost[2*x+(1-cx)]+dx,
                               f.cost[2*y+cy]+dy+1, f.cost[2*y+(1-cy)]+dy);
          first=Math.min(first,value);
          if (report) hist[value]=(hist[value]||0)+1;
          else if (first<=base) break outer;
        }
      }
      base=Math.max(base,first);
    }
    if (base>upper) throw new Error("certified cost exceeds matching construction");
    if (!stored) this.visited++;
    this.memo[key]=base;
    if (report) {
      const cofactors={};
      for (let i=0;i<n;i++) {
        const x=f.vars[i];
        cofactors[x<this.V?"p"+x:"e"+this.edges[x-this.V].join("-")]=[f.cost[2*x],f.cost[2*x+1]];
      }
      return {width:this.k,lower:base,upper,firstGateHistogram:hist,cofactors,
              visited:this.visited,memoBytes:this.memo.length};
    }
    return base;
  }

  solve() {return this.bound((1<<this.E)-1,(1<<this.V)-1,true);}
}

function indexOfBit(bit) {return 31-Math.clz32(bit);}
function popSmall(x) {let n=0;while(x){x&=x-1;n++;}return n;}
function permutationTable(perm) {
  const table=new Uint16Array(1<<perm.length);
  for (let i=1;i<table.length;i++) {
    const bit=i&-i;
    table[i]=table[i^bit]|(1<<perm[indexOfBit(bit)]);
  }
  return table;
}
if (require.main===module) {
  for (const k of (process.argv.length>2?process.argv.slice(2).map(Number):[2,3,4,5,6])) {
    const start=Date.now(), solver=new Ladder(k), result=solver.solve();
    result.seconds=(Date.now()-start)/1000;
    console.log(JSON.stringify(result));
  }
}
module.exports={Ladder};
