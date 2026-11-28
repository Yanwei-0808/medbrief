
const el=id=>document.getElementById(id),node=(tag,parent,txt)=>{const n=document.createElement(tag);if(txt!==undefined)n.textContent=txt;parent.append(n);return n};
let docs=[],facts=[],plan=null,images=[];
function announce(t){el('msg').textContent=t}

function action(id,fn,event='onclick'){el(id)[event]=async()=>{document.body.classList.add('busy');document.querySelector('main').inert=true;try{await fn()}catch(e){announce(e.message)}finally{document.body.classList.remove('busy');document.querySelector('main').inert=false}}}
function clearPlan(){plan=null;el('approved').checked=false;el('slides').replaceChildren()}
function dirty(){if(demoConsent)demoConsent.checked=false;facts=[];el('facts').replaceChildren();el('safe').checked=false;clearPlan()}
function showDocs(){el('docs').replaceChildren();docs.forEach((d,i)=>{const a=node('article',el('docs'));node('strong',a,'资料 '+(i+1)+' · '+d.kind);const t=node('textarea',a);t.value=d.text;t.oninput=()=>{d.text=t.value;dirty()};node('button',a,'移除').onclick=()=>{docs.splice(i,1);dirty();showDocs()}})}
async function append(kind,data){const r=await api('import',data);docs.push({kind,text:r.text});dirty();showDocs()}
action('demo',async()=>{docs=await(await fetch('/example')).json();images=[];el('pics').replaceChildren();dirty();showDocs();announce('已载入合成材料，请复核')})
action('supp',()=>append('护理',{text:'住院第3天\n16:00 首次给药，用药：抗感染方案B。'}))
action('insert',async()=>{const file=el('file').files[0];let data={text:el('raw').value};if(file)data=file.name.toLowerCase().endsWith('.pdf')?{pdf:await base(file)}:{text:await file.text()};if(!data.pdf&&!data.text.trim())throw Error('请提供文本或文件');await append(el('kind').value,data);el('file').value='';el('raw').value=''})
function base(file){return new Promise((ok,no)=>{const r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=no;r.readAsDataURL(file)})}
action('pic',async()=>{const f=el('pic').files[0];if(!f)return;const img=await createImageBitmap(f);if(img.width*img.height>20000000)throw Error('图片过大');const c=node('canvas',el('pics'));c.width=img.width;c.height=img.height;const ctx=c.getContext('2d');ctx.drawImage(img,0,0);images.push(c);let start;c.onclick=e=>{const r=c.getBoundingClientRect(),x=(e.clientX-r.left)*c.width/r.width,y=(e.clientY-r.top)*c.height/r.height;if(start){ctx.fillStyle='black';ctx.fillRect(start.x,start.y,x-start.x,y-start.y);start=null;dirty()}else start={x,y}};dirty()},'onchange')
function showFacts(){el('facts').replaceChildren();facts.forEach(f=>{const a=node('details',el('facts'));node('summary',a,[f.time,f.group,f.status,f.quote].filter(Boolean).join(' · '));node('p',a,'资料 '+f.doc+'（'+f.kind+'）第 '+f.line+' 行：'+f.quote);const l=node('label',a);const ck=node('input',l);ck.type='checkbox';ck.checked=!!f.highlight;l.append(' 医生确认重点，成稿标红');ck.onchange=()=>{f.highlight=ck.checked;el('approved').checked=false}})}
action('extract',async()=>{facts=(await api('extract',{documents:docs,reviewed:el('safe').checked})).facts;clearPlan();showFacts();announce('已整理 '+facts.length+' 条原文事实')})
async function build(ins){if(!facts.length)throw Error('请先复核并整理病例');plan=await api('plan',{facts,scene:el('scene').value,purpose:el('aim').value,minutes:+el('minutes').value,cutoff:el('cutoff').value,focus:el('focus').value,audience:el('aud').value,instruction:ins});el('approved').checked=false;preview();announce('请核对页面及资料依据')}
action('build',()=>build(''));action('rev',()=>build(el('instruction').value));['scene','minutes','aim','focus','aud','cutoff'].forEach(id=>el(id).oninput=clearPlan);el('safe').onchange=()=>{if(!el('safe').checked)dirty()}
action('save',async()=>{if(!plan)throw Error('请先生成汇报');const b=await api('export',{plan,facts,documents:docs,approved:el('approved').checked,images:images.map(c=>c.toDataURL('image/png').split(',')[1])},true);const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='病例汇报.pptx';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);announce('已导出可编辑 PPTX')})

