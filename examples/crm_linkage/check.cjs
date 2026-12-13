// Run the exact offline dashboard script with plain DOM stand-ins, then compare every row.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const page = fs.readFileSync('index.html', 'utf8');
const report = JSON.parse(fs.readFileSync('results.json', 'utf8'));
const embedded = page.match(/type="application\/json">([\s\S]*?)<\/script>/)[1];
assert.deepEqual(JSON.parse(embedded), report);
const script = page.match(/<script>([\s\S]*?)<\/script>/)[1];
const ids = {};
function button(dataset) {
  return {dataset, addEventListener(event, fn) { this[event] = fn; },
    setAttribute(name, val) { this[name] = val; }};
}
for (const [, id] of page.matchAll(/\bid="([^"]+)"/g)) ids[id] = button({});
ids.results.textContent = embedded;
ids.cut.value = -4;
const groups = {};
for (const attr of ['p', 'k']) {
  groups['[data-' + attr + ']'] = [...page.matchAll(new RegExp('data-' + attr + '="(-?\\d+)"', 'g'))]
    .map(m => button({[attr]: m[1]}));
}
const document = {getElementById: name => ids[name], querySelectorAll: sel => groups[sel]};
vm.runInNewContext(script, {document}, {timeout: 2000});
let checks = 0;
for (const btn of groups['[data-p]']) {
  btn.click();
  const p = btn.dataset.p;
  for (let k = -4; k <= 24; k += 2) {
    ids.cut.value = k;
    ids.cut.input();
    const m = report.scenarios[p];
    const expected = [m.first, m.exact, m[k], report.posthoc[p].frozen[k]];
    const cells = [...ids.rows.innerHTML.matchAll(/<td>([\d.]+)<\/td>/g)]
      .map(x => Number(x[1].replaceAll('.', '')));
    assert.deepEqual(cells, expected.flatMap(v => [v.correct, v.wrong, v.review]));
    for (const v of expected) {
      assert.equal(v.correct + v.wrong + v.review, report.n);
      assert.equal(v.wrong_absent + v.review - v.review_known, report.n * p / 100);
    }
    checks += cells.length;
  }
}
assert.equal(checks, 720);
for (const b of groups['[data-k]']) {
  b.click();
  assert.equal(Number(ids.cut.value), Number(b.dataset.k));
  assert.equal(b['aria-pressed'], 'true');
}
console.log('VERIFIED', checks, 'visible counts across 60 settings and 3 presets');
