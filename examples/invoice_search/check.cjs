// Check the browser-independent report logic against every published count.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync(__dirname+'/index.html','utf8');
const report=JSON.parse(fs.readFileSync(__dirname+'/results.json','utf8'));
class Element {
  children=[];
  appendChild(x){this.children.push(x)}
  replaceChildren(){this.children=[]}
  addEventListener(ev,fn){this[ev]=fn}
}
const ids={};
for(const [,id] of html.matchAll(/\bid="([^"]+)"/g))ids[id]=new Element();
ids.data.textContent=html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1];
assert.deepEqual(JSON.parse(ids.data.textContent),report);
ids.case.value='digit';ids.method.value='gate';ids.k.value='3';
const document={getElementById:id=>ids[id],createElement:()=>new Element()};
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{document},{timeout:2000});
const num=e=>Number(e.textContent.replace(/[^0-9]/g,''));
let tested=0;
for(const [s,r] of Object.entries(report.scenarios)){
  if(s==='new')continue;
  ids.case.value=s;ids.case.change();
  for(const [method,m] of Object.entries(r.methods)){
    ids.method.value=method;ids.method.change();
    for(const [i,k] of report.k.entries()){
      ids.k.value=String(k);ids.k.change();
      assert.equal(num(ids.hit),m.hit[i]);
      assert.equal(num(ids.miss),r.n-m.hit[i]);
      assert.equal(num(ids.alerts),report.scenarios.new.methods[method].alerts);
      assert.equal(ids.body.children.length,5);
      assert.equal(ids.body.children.filter(tr=>tr.className==='active').length,1);
      const cards=ids.evidence.children;
      assert.equal(cards.length,Math.min(report.examples.collision.order[method].length,k));
      assert.equal(cards.filter(card=>card.className==='card yes').length,
        report.examples.collision.order[method].slice(0,k).filter(c=>c[3]).length);
      tested++;
    }
  }
}
assert.equal(tested,75);
console.log('VERIFIED',tested,'dashboard states, selected rows, counts and example cards');
