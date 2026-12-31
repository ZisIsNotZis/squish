// Check the generated dashboard logic and the template without launching a browser.
const fs=require('node:fs')
const vm=require('node:vm')
const page=fs.readFileSync('index.html','utf8')
const template=fs.readFileSync('view.template','utf8')
const generated=page.match(/const data=(.*)\nfunction evaluate/)
if(!generated)throw Error('generated page data not found')
const data=JSON.parse(generated[1])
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
if(!recent||recent[0][0]!=='observable'||recent[1][0]!=='unordered')throw Error('recent certified versions missing')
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
if(!el('open').textContent.includes('剩余问题'))throw Error('open question missing')
if(!el('stages').innerHTML.includes(num(data[1].upper)))throw Error('stage table missing candidate')
const [prev,next]=data[1].comparison,gateDelta=prev[1]-next[1],depthDelta=next[2]-prev[2]
const gateDeltaText=gateDelta>=0?'减少 '+num(gateDelta):'增加 '+num(-gateDelta)
const depthDeltaText=depthDelta>=0?'增加 '+num(depthDelta):'减少 '+num(-depthDelta)
if(!el('summary').textContent.includes('门数变化 '+gateDeltaText))throw Error('dynamic recent gate delta missing')
if(!el('summary').textContent.includes('深度变化 '+depthDeltaText))throw Error('dynamic recent depth delta missing')
if(!template.includes('href="FORMULAS.md"'))throw Error('formula experiment link missing')
el('size').value='0';load()
if(!el('summary').textContent.includes(num(data[0].upper)))throw Error('8 token summary did not update')
if(!el('support').hidden)throw Error('16 token support panel should hide for 8 token')
console.log('template UI summary and context switch ok')
`,{document:uiDocument,console,template})
