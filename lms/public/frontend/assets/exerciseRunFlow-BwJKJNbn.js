var e={python:`with open("stdin", "r") as f:
    data = f.read()

inputs = data.split() if len(data) else []

# inputs is a list of strings
# write your code below

`,javascript:`const fs = require('fs');

let input = fs.readFileSync('/app/stdin', 'utf8').trim();
const inputs = input.split("\\n");
// inputs is an array of strings
// write your code below
`};function t(t){return e[(t??``).toLowerCase()]??``}var n={python:`python`,javascript:`node`},r={python:`py`,javascript:`js`};function i(e){let t=e?.toLowerCase()||`python`;return n[t]??t}function a(e){return`solution.${r[e?.toLowerCase()??``]??`txt`}`}function o(e){return e instanceof Error?e.message:String(e)}function s(e){return[...e].sort((e,t)=>e.idx-t.idx)}async function c(e){let{cases:t,command:n,execute:r,onLine:i}=e,a=e.now??(()=>performance.now()),s=[],c=[];for(let e of t){i({text:`$ ${n}`,stream:`command`});let t=a(),l;try{l=await r(e.input)}catch(e){return i({text:o(e),stream:`stderr`}),null}c.push((a()-t)/1e3),s.push(l),i({text:l,stream:`stdout`})}return{outputs:s,elapsed:c}}function l(e,t){let n=new Map(t.map(e=>[e.idx,e]));return e.map((e,t)=>{let r=n.get(e.idx??t+1),i=r?r.hidden:1;return{idx:e.idx??t+1,status:e.status===`Passed`?`Passed`:`Failed`,hidden:i,input:e.input,output:e.output,expected_output:i?null:e.expected_output,elapsed:null}})}function u(e,t){return(n,r)=>{n===t()&&e(r)}}export{s as a,a as c,o as i,c as n,l as o,u as r,i as s,t};