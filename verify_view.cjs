// Evaluate this project's generated script in a minimal, browser-free UI stub.
const fs=require('node:fs')
const vm=require('node:vm')
const src=fs.readFileSync('index.html','utf8').split('<script>')[1].split('</script>')[0]
const elements={}
const document={getElementById:id=>elements[id]??={style:{},value:'1'}}
vm.runInNewContext(src+`
for(const d of data){
 let count=0
 for(let x=0;x<d.rows.length;x++){
  const {model,ideal}=evaluate(d,x)
  if(model!==d.rows[x])throw Error(x)
  count+=+(model!==ideal)
 }
 if(count!==d.taskErrors)throw Error(count)
 console.log(d.n,d.rows.length,count)
}
for(const [input,label] of [[888,"F"],[120,"P"]]){example(input);if(evaluate(d,x).model.at(-1)!==label)throw Error(input)}
flip(1);el('size').value='0';load();flip(4)
`,{document,console})
