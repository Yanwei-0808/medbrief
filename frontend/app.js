
const el=id=>document.getElementById(id),node=(tag,parent,txt)=>{const n=document.createElement(tag);if(txt!==undefined)n.textContent=txt;parent.append(n);return n};
let docs=[],facts=[],plan=null,images=[];
function announce(t){el('msg').textContent=t}

function action(id,fn,event='onclick'){el(id)[event]=async()=>{document.body.classList.add('busy');announce('正在处理，请稍候…');document.querySelector('main').inert=true;try{await fn()}catch(e){
    if (['build', 'rev', 'save'].includes(id)) showIssue('操作未完成', e.message, el(id));
    else announce(e.message);
}finally{document.body.classList.remove('busy');document.querySelector('main').inert=false}}}
function clearPlan(){plan=null;el('approved').checked=false;el('slides').replaceChildren()}
function dirty(){if(demoConsent)demoConsent.checked=false;facts=[];el('facts').replaceChildren();el('safe').checked=false;clearPlan()}
function showDocs(){el('docCount').textContent=docs.length+' 份资料';el('docs').replaceChildren();docs.forEach((d,i)=>{const a=node('article',el('docs'));node('strong',a,'资料 '+(i+1)+' · '+d.kind);const t=node('textarea',a);t.value=d.text;t.oninput=()=>{d.text=t.value;dirty()};node('button',a,'移除').onclick=()=>{docs.splice(i,1);dirty();showDocs()}})}
async function append(kind,data){const r=await api('import',data);docs.push({kind,text:r.text});dirty();showDocs();announce('添加成功：已添加 '+docs.length+' 份资料，请在右侧复核后继续');el('docs').lastElementChild?.scrollIntoView({block:'nearest',behavior:'smooth'})}
action('demo',async()=>{docs=await(await fetch('/example')).json();images=[];el('pics').replaceChildren();dirty();showDocs();announce('已载入合成材料，请复核')})
action('supp',()=>append('护理',{text:'住院第3天\n16:00 首次给药，用药：抗感染方案B。'}))
action('insert',async()=>{const file=el('file').files[0];let data={text:el('raw').value};if(file)data=file.name.toLowerCase().endsWith('.pdf')?{pdf:await base(file)}:{text:await file.text()};if(!data.pdf&&!data.text.trim())throw Error('尚未添加：请先在左侧粘贴记录或选择 TXT / PDF 文件，也可点击「体验演示病例」');await append(el('kind').value,data);el('file').value='';el('raw').value=''})
function base(file){return new Promise((ok,no)=>{const r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=no;r.readAsDataURL(file)})}
action('pic',async()=>{const f=el('pic').files[0];if(!f)return;const img=await createImageBitmap(f);if(img.width*img.height>20000000)throw Error('图片过大');const c=node('canvas',el('pics'));c.width=img.width;c.height=img.height;const ctx=c.getContext('2d');ctx.drawImage(img,0,0);images.push(c);let start;c.onclick=e=>{const r=c.getBoundingClientRect(),x=(e.clientX-r.left)*c.width/r.width,y=(e.clientY-r.top)*c.height/r.height;if(start){ctx.fillStyle='black';ctx.fillRect(start.x,start.y,x-start.x,y-start.y);start=null;dirty()}else start={x,y}};dirty()},'onchange')
function factDay(time) {
    const day = /^住院第\s*(\d+)\s*天$/.exec(time);
    if (day) return {label: '住院第' + Number(day[1]) + '天', type: 0, order: Number(day[1])};
    const date = /^(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})日?$/.exec(time);
    if (date) {
        const label = [date[1], date[2].padStart(2, '0'), date[3].padStart(2, '0')].join('-');
        return {label, type: 1, order: Number(label.replaceAll('-', ''))};
    }
    return {label: '住院日待核实', type: 2, order: 0};
}

function showFacts() {
    const container = el('facts');
    container.replaceChildren();
    const days = new Map();
    for (const fact of facts) {
        const day = factDay(fact.time);
        if (!days.has(day.label)) days.set(day.label, {...day, items: []});
        days.get(day.label).items.push(fact);
    }
    const ordered = [...days.values()].sort((a, b) => a.type - b.type || a.order - b.order);
    ordered.forEach((day, index) => {
        const section = node('details', container);
        section.className = 'fact-day';
        section.open = index === 0;
        const heading = node('summary', section);
        node('strong', heading, day.label);
        node('small', heading, day.items.length + ' 条');
        for (const fact of day.items) {
            const item = node('details', section);
            node('summary', item, [fact.group, fact.status, fact.quote].filter(Boolean).join(' · '));
            node('p', item, '资料 ' + fact.doc + '（' + fact.kind + '）第 ' + fact.line + ' 行：' + fact.quote);
            const label = node('label', item);
            const check = node('input', label);
            check.type = 'checkbox';
            check.checked = !!fact.highlight;
            label.append(' 医生确认重点，成稿标红');
            check.onchange = () => {
                fact.highlight = check.checked;
                el('approved').checked = false;
            };
        }
    });
}

function showIssue(title, message, field) {
    const dialog = el('reviewDialog');
    const details = field?.closest('details');
    if (details) details.open = true;
    el('reviewTitle').textContent = title;
    el('reviewMessage').textContent = message;
    dialog.onclose = () => field?.focus();
    announce(message);
    dialog.showModal();
    return false;
}

function requireReview(id, message) {
    return el(id).checked || showIssue('请先完成复核', message, el(id));
}
action('extract',async()=>{if (!requireReview('safe', '请先核对所有文本和图片中的身份信息，勾选复核框后再继续。')) return;facts=(await api('extract',{documents:docs,reviewed:el('safe').checked})).facts;clearPlan();showFacts();announce('已整理 '+facts.length+' 条原文事实');goStep(2)})
async function build(instruction) {
    if (!facts.length) throw Error('请先复核并整理病例');
    const day = el('cutoff');
    if (!el('aim').value.trim()) {
        return showIssue('缺少讨论目的', '请填写本次汇报希望解决的问题，例如「讨论术前准备」。', el('aim'));
    }
    const minutes = el('minutes');
    if (!minutes.value || !minutes.validity.valid) {
        return showIssue('汇报时长填写有误', '请填写 1 至 90 之间的整数分钟。', minutes);
    }
    if (!day.validity.valid) {
        return showIssue('资料截止日填写有误', '请填写大于零的整数，例如 3；没有截止日可以留空。', day);
    }
    const cutoff = day.value ? '住院第' + day.value.replace(/^0+/, '') + '天' : '';
    plan = await api('plan', {
        facts, scene: el('scene').value, purpose: el('aim').value,
        minutes: +el('minutes').value, cutoff, focus: el('focus').value,
        audience: el('aud').value, instruction
    });
    el('approved').checked = false;
    preview();
    goStep(3);
    announce('请核对页面及资料依据');
}
action('build',()=>build(''));action('rev', () => {
    const field = el('instruction');
    if (!field.value.trim()) return showIssue('缺少调整要求', '请输入希望调整的内容，例如「把检验提前」。', field);
    return build(field.value.trim());
});['scene','minutes','aim','focus','aud','cutoff'].forEach(id=>el(id).oninput=clearPlan);el('safe').onchange=()=>{if(!el('safe').checked)dirty()}
action('save',async()=>{
    if (!plan) throw Error('请先生成汇报');
    const index = plan.slides.findIndex(slide => !slide.title.trim());
    if (index >= 0) {
        selectSlide(index);
        return showIssue('缺少幻灯片标题', '请补充第 ' + (index + 1) + ' 页的标题后再导出。',
            el('slides').children[index].querySelector('input'));
    }
    if (!requireReview('approved', '请核对最终幻灯片内容和图片，勾选复核框后再导出。')) return;const b=await api('export',{plan,facts,documents:docs,template:el("pptTemplate").value||undefined,approved:el('approved').checked,images:images.map(c=>c.toDataURL('image/png').split(',')[1])},true);const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='病例汇报.pptx';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);announce('已导出可编辑 PPTX')})


let currentSlide=0;
function goStep(step){
 if(step===2&&!facts.length){announce('请先确认资料并整理病例事实');return}
 if(step===3&&!plan){announce('请先生成汇报');return}
 document.querySelectorAll('.screen').forEach((s,i)=>s.hidden=i+1!==step);
 document.querySelectorAll('.step').forEach(b=>{b.classList.toggle('active',+b.dataset.step===step);b.setAttribute('aria-current',+b.dataset.step===step?'step':'false')});
}
document.querySelectorAll('[data-step],[data-go]').forEach(b=>b.onclick=()=>goStep(+(b.dataset.step||b.dataset.go)));
document.querySelectorAll('[data-scene]').forEach(b=>b.onclick=()=>{el('scene').value=b.dataset.scene;clearPlan();document.querySelectorAll('[data-scene]').forEach(c=>c.classList.toggle('selected',b===c))});
function selectSlide(index){const cards=[...el('slides').children];currentSlide=Math.max(0,Math.min(index,cards.length-1));cards.forEach((c,i)=>c.hidden=i!==currentSlide);[...el('thumbs').children].forEach((b,i)=>b.classList.toggle('selected',i===currentSlide));el('slideCount').textContent=(currentSlide+1)+' / '+cards.length;el('prev').disabled=currentSlide===0;el('next').disabled=currentSlide===cards.length-1}
el('prev').onclick=()=>selectSlide(currentSlide-1);el('next').onclick=()=>selectSlide(currentSlide+1);
el('quick').onclick=()=>{el('instruction').value='把检验提前';el('rev').click()};
el('present').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.querySelector('.slide-stage').requestFullscreen()}catch(e){announce('当前环境不支持全屏预览')}};
