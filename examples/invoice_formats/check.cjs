// Check the public, self-contained viewer against the Python results.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(__dirname+'/index.html','utf8');
const report=JSON.parse(fs.readFileSync(__dirname+'/results.json','utf8'));
class Element {
  children=[];
  appendChild(o){this.children.push(o)}
  replaceChildren(){this.children=[]}
  add(o){this.children.push(o)}
  addEventListener(ev,fn){this[ev]=fn}
}
const ids={};
for(const [,id] of html.matchAll(/\bid="([^"]+)"/g))ids[id]=new Element();
ids.data.textContent=html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1];
const db=JSON.parse(ids.data.textContent);
assert.deepEqual(db.summary,report);
function Option(text,value){this.text=text;this.value=value}
const document={getElementById:id=>ids[id],createElement:()=>new Element()};
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{document,Option},{timeout:2000});
assert.equal(ids.pair.children.length,48);
assert.match(ids.title.textContent,/31 · Mismo total/);
assert.match(ids.action.textContent,/Revisión/);
ids.strategy.value='shortcut';ids.strategy.change();
assert.match(ids.action.textContent,/Fusión errónea/);
let n=0;
for(const mode of ['clear','blur','xml'])for(const strategy of ['full','shortcut']){
  ids.mode.value=mode;ids.mode.change();ids.strategy.value=strategy;ids.strategy.change();
  for(const [i,row] of db.rows.entries()){
    ids.pair.value=String(i);ids.pair.change();
    assert.equal(ids.body.children.length,8);
    assert.ok(ids.title.textContent.startsWith(row.id));
    const a=row[mode][strategy],bad=a==='one'&&row.expected!=='one';
    assert.ok(ids.action.textContent.startsWith(bad?'Fusión':a==='review'?'Revisión':a==='one'?'Copia':'Dos'));
    assert.equal(ids.errors.textContent,report.metrics[mode][strategy].false_merges+' / 24');
    n++;
  }
}
ids.next.click();assert.equal(ids.pair.value,'0');ids.prev.click();assert.equal(ids.pair.value,'47');
console.log('VERIFIED',n,'combinations and both navigation boundaries');
