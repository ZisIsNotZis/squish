// Check the generated dashboard logic and the template without launching a browser.
const fs=require('node:fs')
const vm=require('node:vm')
const page=fs.readFileSync('index.html','utf8')
const template=fs.readFileSync('view.template','utf8')
const generated=page.match(/const data=(.*)\nfunction evaluate/)
if(!generated)throw Error('generated page data not found')
const data=JSON.parse(generated[1])
function readAag(n,name){
 const lines=fs.readFileSync(`results/dyck${n}/${name}.aag`,'utf8').trim().split(/\r?\n/)
 const [tag,m,inputs,latches,outputs,ands]=lines[0].split(/\s+/).map((x,i)=>i?Number(x):x)
 if(tag!=='aag'||inputs!==n-1||latches!==0)throw Error('unexpected AAG header '+name)
 const outs=lines.slice(n,n+outputs).map(Number),nodes=[]
 for(let i=0;i<ands;i++){const [wire,a,b]=lines[n+outputs+i].split(/\s+/).map(Number);if(wire!==2*(n+i))throw Error('AAG gate order');nodes.push([a,b])}
 return {outs,nodes}
}
function checkSnippets(d){
 const raw=readAag(d.n,'raw'),best=readAag(d.n,d.best)
 if(d.snippets.length!==d.n-1)throw Error('output position count')
 for(let p=0;p<d.n-1;p++)for(let bit=0;bit<2;bit++){
  const out=p*2+bit
  for(const [name,source,s] of [['raw',raw,d.snippets[p][bit].raw],['best',best,d.snippets[p][bit].best]]){
   if(s.root!==source.outs[out])throw Error(`${name} snippet output mismatch ${p}/${bit}`)
   if(s.nodes.length>56)throw Error(`${name} snippet exceeds gate cap`)
   const shown=new Map(s.nodes.map(([id,a,b])=>[id,[a,b]])),seen=new Set(),stack=[s.root>>1]
   while(stack.length){const id=stack.pop();if(id<d.n||seen.has(id))continue;seen.add(id);const pair=source.nodes[id-d.n];if(!pair)throw Error(`${name} dependency wire out of range`);stack.push(pair[0]>>1,pair[1]>>1)}
   if(seen.size!==s.deps)throw Error(`${name} full dependency count mismatch at ${p}/${bit}`)
   for(const [id,a,b] of s.nodes){const actual=source.nodes[id-d.n];if(!actual||actual[0]!==a||actual[1]!==b)throw Error(`${name} snippet contains a non-source gate`)}
   if((s.root>>1)>=d.n&&!shown.has(s.root>>1))throw Error(`${name} snippet omits its output gate`)
  }
 }
}
for(const d of data)checkSnippets(d)
const source=page.split('<script>')[1].split('</script>')[0]
const elements={}
const document={getElementById:id=>elements[id]??={style:{},value:'1'}}
vm.runInNewContext(source+`
for(const d of data){
 let count=0
 for(let x=0;x<d.rows.length;x++){
  const {model,ideal}=evaluate(d,x)
  if(model!==d.rows[x])throw Error('output mismatch at '+x)
  count+=+(model!==ideal)
 }
 if(count!==d.taskErrors)throw Error('task error count '+count)
 console.log(d.n,d.rows.length,count)
}
const recent=data.find(d=>d.n===16).comparison
if(!recent||recent[0][0]!=='shallow'||recent[1][0]!=='regroup')throw Error('recent certified versions missing')
const gateDelta=recent[0][1]-recent[1][1],depthDelta=recent[1][2]-recent[0][2]
if(gateDelta<=0)throw Error('recent version gate count did not improve')
for(const [input,label] of [[888,"F"],[120,"P"]]){example(input);if(evaluate(d,x).model.at(-1)!==label)throw Error(input)}
flip(1);el('size').value='0';load();flip(4)
`,{document,console})

const templateScript=template.split('<script>')[1].split('</script>')[0].replace('const data=__DATA__','const data='+generated[1])
const ui={}
const uiDocument={getElementById:id=>ui[id]??={style:{},value:'1'}}
vm.runInNewContext(templateScript+`
if(!el('summary').textContent.includes(num(data[1].upper)))throw Error('summary omits dynamic upper bound')
if(!el('summary').textContent.includes(num(data[1].lower)))throw Error('summary omits proved lower bound')
if(!data[1].boundary.every(x=>el('bars').innerHTML.includes(num(x))))throw Error('missing barrier data')
if(!el('open').textContent.includes('剩余问题'))throw Error('open question missing')
if(!el('stages').innerHTML.includes(num(data[1].upper)))throw Error('stage table missing candidate')
const [prev,next]=data[1].comparison,gateDelta=prev[1]-next[1],depthDelta=next[2]-prev[2]
const gateDeltaText=gateDelta>=0?'减少 '+num(gateDelta):'增加 '+num(-gateDelta)
const depthDeltaText=depthDelta>=0?'增加 '+num(depthDelta):'减少 '+num(-depthDelta)
if(!el('summary').textContent.includes('门数变化 '+gateDeltaText))throw Error('dynamic recent gate delta missing')
if(!el('summary').textContent.includes('深度变化 '+depthDeltaText))throw Error('dynamic recent depth delta missing')
if(!template.includes('href="FORMULAS.md"'))throw Error('formula experiment link missing')
if(!template.includes('href="RESEARCH.md"'))throw Error('research map entry missing')
if(!el('coneStats').innerHTML.includes('完整依赖'))throw Error('local cone dependency counts missing')
if(!el('cones').innerHTML.includes('<svg'))throw Error('local cone wiring missing')
if(!el('cones').innerHTML.includes('原始电路')||!el('cones').innerHTML.includes('最小实测电路'))throw Error('paired cone views missing')
el('size').value='0';load()
if(!el('summary').textContent.includes(num(data[0].upper)))throw Error('8 token summary did not update')
if(!el('support').hidden)throw Error('16 token support panel should hide for 8 token')
if(el('outpos').innerHTML.split('<option').length-1!==7)throw Error('8 token output selector did not update')
el('outpos').value='6';el('outbit').value='1';showCone()
if(!el('coneStats').innerHTML.includes(num(data[0].snippets[6][1].raw.deps)))throw Error('output selector failed to update dependency count')
console.log('template UI summary and context switch ok')
`,{document:uiDocument,console,template})
