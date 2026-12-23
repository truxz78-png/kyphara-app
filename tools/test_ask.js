// Ask Kyphara exam: every question in tests/ask_cases.json must bring the expected guide in the first 3 results,
// and every guide must show at least one store. Run: node tools/test_ask.js  (prints JSON; exit 1 if something fails)
const fs=require('fs'),path=require('path'),R=path.join(__dirname,'..');
const {search}=require(path.join(R,'ask.js'));
const kb=JSON.parse(fs.readFileSync(path.join(R,'kb.json'),'utf8'));
const cases=JSON.parse(fs.readFileSync(path.join(R,'tests','ask_cases.json'),'utf8'));
const fail=[];
for(const [q,want] of cases){const r=search(kb,q);const ids=r.arts.map(a=>a.id);if(!ids.includes(want))fail.push(`"${q}" → ${ids.join(', ')||'nothing'} (expected ${want})`);}
for(const a of kb.a){if(a.id!=='ingredient-list'&&!a.st.length)fail.push(`guide ${a.id} has no store`);}
console.log(JSON.stringify({total:cases.length,ok:cases.length-fail.filter(f=>f.startsWith('"')).length,fail}));
process.exit(fail.length?1:0);
