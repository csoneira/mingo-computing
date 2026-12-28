// Pure browser-script model checks without DOM or network dependencies.
// Actual browser rendering is a separate qualification.
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const source=fs.readFileSync(process.argv[2],"utf8").split("<script>")[1].split("</script>")[0];
const context=vm.createContext({});
new vm.Script(source); // Parse complete script, including initialization.
const boundary=source.lastIndexOf("\nnavigation();");
assert.ok(boundary>0);
vm.runInContext(source.slice(0,boundary),context);
const result=vm.runInContext(`(()=>{
 const t="2026-12-16T10:00:00+00:00",now=Date.parse(t)+3600000;
 const rows=[
  {station:1,task:2,time:t,completion:.6,retention:null,duration_s:null,acquisition:"small"},
  {station:1,task:2,time:t,completion:1,retention:.94,duration_s:4.7,acquisition:"large"},
  {station:3,task:2,time:t,completion:-1,retention:null,acquisition:"legacy"},
  {station:0,task:0,time:t,completion:1,retention:1,acquisition:"sim"},
  {station:2,task:2,time:"2026-12-14T00:00:00+00:00",completion:1,retention:1,duration_s:9.2,acquisition:"older"}
 ];
 const range=executionWindow(rows,"24",now);
 return {domains:Object.keys(domains),simulation:domains.Simulation.map(x=>x[0]),reconstruction:domains.Reconstruction.map(x=>x[0]),tasks:taskLabels.length,
 range,defaultHours:executionHours,allRange:executionWindow(rows,"all",now),
 allSeries:executionSeries(rows,2,"completion",executionWindow(rows,"all",now),[0,1,2,3,4]),
 completion:executionSeries(rows,2,"completion",range,[0,1,2,3,4]),
 retention:executionSeries(rows,2,"retention",range,[0,1,2,3,4]),
 duration:executionSeries(rows,2,"duration_s",range,[0,1,2,3,4])};
})()`,context);
const out=JSON.parse(JSON.stringify(result));
assert.deepEqual(out.domains,["Simulation","Reconstruction"]);
assert.deepEqual(out.simulation,["Digital Twin","Parameter Space"]);
assert.deepEqual(out.reconstruction,["Overview","Execution","Calibration","Histograms","Metadata Plots","Metadata QA","Operations","Config files","Task configs","Stage 0"]);
assert.equal(out.tasks,5);
assert.equal(out.range[1]-out.range[0],86400000);
assert.equal(out.defaultHours,"all");
assert.equal(out.allSeries[2].points.length,1);
assert.ok(out.allRange[0]<out.allSeries[2].points[0][0]);
assert.ok(out.allRange[1]>out.completion[1].points[0][0]);
assert.equal(out.completion.length,5);
assert.deepEqual(out.completion[1].points.map(p=>p[1]),[.6,1]);
assert.equal(out.completion[1].color,"#ff7f0e");
assert.equal(out.completion[3].points[0][1],0);
assert.equal(out.completion[3].points[0][2].legacy,true);
assert.equal(out.completion[0].points.length,0);
assert.equal(out.completion[2].points.length,0);
assert.equal(out.retention[1].points.length,1);
assert.equal(out.retention[1].points[0][1],.94);
assert.equal(out.retention[3].points.length,0);
assert.deepEqual(out.duration[1].points.map(p=>p[1]),[4.7]);
assert.equal(out.duration[2].points.length,0);
assert.equal(out.duration[3].points.length,0);
console.log("Scientific navigation and execution series model PASS; browser rendering not tested");
