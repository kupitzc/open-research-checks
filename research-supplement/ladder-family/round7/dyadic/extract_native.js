"use strict";
const fs=require("node:fs"),{Packed}=require("./packed"),{save}=require("./packproof");
const [width,source,target,mode]=process.argv.slice(2), k=Number(width),solver=new Packed(k,3600);
if(fs.statSync(source).size!==solver.memo.length)throw Error("unexpected packed table length");
const fd=fs.openSync(source,"r");
try {
 const data=Buffer.from(solver.memo.buffer,solver.memo.byteOffset,solver.memo.byteLength);
 let pos=0;
 while(pos<data.length) {
   const read=fs.readSync(fd,data,pos,data.length-pos,pos);
   if(!read)throw Error("premature EOF");
   pos+=read;
 }
} finally {fs.closeSync(fd);}
const endOnly=mode==="end";
const lower=endOnly?1+solver.childValue(solver.se-1,solver.sv-1,0,0,solver.frames[solver.v+solver.m]):
                    solver.value(solver.se-1,solver.sv-1,true);
console.log(JSON.stringify({width:k,lower,cofactors:solver.rootCofactors,histogram:solver.rootHistogram}));
save(solver,lower,target,endOnly);
