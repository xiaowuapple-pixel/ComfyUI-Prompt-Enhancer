import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
let extension;
const source = readFileSync(new URL("../web/h3_prompt_inputs.js",import.meta.url),"utf8");
runInNewContext(source.replace(/^import .*;/,""),{
  app:{ registerExtension(e){extension=e;} },requestAnimationFrame:f=>f()
});
const node = {type:"H3Prompt",inputs:[{name:"Video 1",type:"VIDEO"}],
  addInput(name,type){this.inputs.push({name,type});},
  removeInput(i){this.inputs.splice(i,1);},setSize(){},computeSize(){},setDirtyCanvas(){}};
extension.nodeCreated(node);
for(const group of ["Video","Video Audio","Audio"]){
  for(let i=1;i<=3;i++){
    const socket=node.inputs.find(s=>s.name===group+" "+i);
    assert.equal(socket.type,group==="Video"?"IMAGE":"AUDIO");
    socket.link=i-1;
    node.onConnectionsChange();
  }
}
assert.equal(node.inputs.length,10);
node.inputs.find(s=>s.name==="Video 2").link=null;
node.onConnectionsChange();
assert.equal(node.inputs.length,10);
console.log("PASS dynamic 3 frame, 3 soundtrack and 3 standalone audio sockets");
