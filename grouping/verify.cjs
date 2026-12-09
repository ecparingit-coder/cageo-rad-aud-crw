/* Run the same calculation functions used by the offline page. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8');
const logic = html.match(/<script id="logic">([\s\S]+?)<\/script>/)[1];
const example = JSON.parse(html.match(/id="example">([\s\S]+?)<\/script>/)[1]);
const ctx = {assert, example, console};
vm.runInNewContext(logic + `
const archived = normalise(example);
for (const [group,mean,az] of [["A",336.433,175.1],["B",336.561,170.8]]) {
  const s=summary(archived.filter(r=>r.group===group));
  assert.equal(s.n,19);
  assert.equal(s.near,13);
  assert.equal(s.mean.toFixed(3),mean.toFixed(3));
  assert.equal(s.azimuth.toFixed(1),az.toFixed(1));
}
assert.equal(JSON.stringify(normalise(parseCSV(csvString(archived)))),JSON.stringify(archived));
const generated=alternate(archived);
const perturbed=normalise(archived.map(r=>({...r,dx:r.dx+98,dy:-r.dy,region:"irrelevant"})).reverse());
assert.deepEqual(alternate(perturbed).map(r=>r.group),generated.map(r=>r.group));
assert.deepEqual(generated.map(r=>r.id),archived.map(r=>r.id));
assert.equal(generated.filter(r=>r.group==="A").length,19);
const odd=normalise(archived.slice(0,7).map(r=>({...r,group:""})));
assert.equal(alternate(odd).filter(r=>r.group==="A").length,4);
assert.throws(()=>normalise([archived[0],archived[0]]),/unique/);
assert.throws(()=>normalise([{...archived[0],x:0,y:0},archived[1]]),/nonzero/);
assert.throws(()=>normalise([{...archived[0],dx:""},archived[1]]),/both displacement/);
assert.throws(()=>normalise([{...archived[0],group:""},archived[1]]),/all groups/);
assert.equal(parseCSV('id,station\\n1,"A, B"')[0].station,'A, B');
const ga=summary(generated.filter(r=>r.group==="A"));
const gb=summary(generated.filter(r=>r.group==="B"));
console.log("PASS: archived groups, mean radii, near counts, azimuths, CSV round trip, new splits and invalid inputs.");
console.log("Alternative split mean radii (km):",ga.mean.toFixed(3),gb.mean.toFixed(3));
`,ctx);
