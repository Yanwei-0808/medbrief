
const el=id=>document.getElementById(id),node=(tag,parent,txt)=>{const n=document.createElement(tag);if(txt!==undefined)n.textContent=txt;parent.append(n);return n};
let docs=[],facts=[],plan=null,images=[];
const statusLabels = {guide:'操作提示', success:'已完成', busy:'处理中', error:'需要处理'};
const stepHints = [
    '请核对资料中的身份信息，确认后进入汇报设置。',
    '请选择汇报场景，核对病例事实后生成汇报。',
    '请逐页核对标题、内容和资料依据，确认后导出。'
];
function announce(message, tone = 'guide') {
    el('msg').dataset.tone = tone;
    el('msgLabel').textContent = statusLabels[tone];
    el('msgText').textContent = message;
}

function action(id,fn,event='onclick'){el(id)[event]=async()=>{document.body.classList.add('busy');announce('正在处理，请稍候…','busy');document.querySelector('main').inert=true;try{await fn()}catch(e){
    if (['build', 'rev', 'save'].includes(id)) showIssue('操作未完成', e.message, el(id));
    else showIssue('操作未完成', e.message, el(id));
}finally{document.body.classList.remove('busy');document.querySelector('main').inert=false}}}
const settingsIds = ['scene','minutes','aim','focus','aud','cutoff'];
let builtSettings = null;
let previousDraft = null;
function settings() { return settingsIds.map(id => el(id).value); }
function refreshSettings() {
    const changed = plan && JSON.stringify(settings()) !== JSON.stringify(builtSettings);
    el('draftStatus').textContent = changed ? '设置已更改，当前稿仍可预览' : '';
    el('build').textContent = plan ? '重新生成汇报 →' : '生成汇报 →';
}
function clearPlan(){plan=null;previousDraft=null;builtSettings=null;el('restoreDraft').hidden=true;refreshSettings();el('approved').checked=false;el('slides').replaceChildren()}
function dirty(){if(demoConsent)demoConsent.checked=false;facts=[];el('facts').replaceChildren();el('safe').checked=false;clearPlan()}
function showDocs(){el('docCount').textContent=docs.length+' 份资料';el('docs').replaceChildren();docs.forEach((d,i)=>{const a=node('article',el('docs'));node('strong',a,'资料 '+(i+1)+' · '+d.kind);const t=node('textarea',a);t.value=d.text;t.oninput=()=>{d.text=t.value;dirty()};node('button',a,'移除').onclick=()=>{docs.splice(i,1);dirty();showDocs()}})}
async function append(kind,data){const r=await api('import',data);docs.push({kind,text:r.text});dirty();showDocs();announce('添加成功：已添加 '+docs.length+' 份资料，请在右侧复核后继续','success');el('docs').lastElementChild?.scrollIntoView({block:'nearest',behavior:'smooth'})}
action('demo',async()=>{if (docs.length || images.length || plan || hasPending()) {
    const dialog = el('replaceDialog');
    dialog.returnValue = 'cancel';
    const decision = new Promise(resolve => dialog.addEventListener('close', () => resolve(dialog.returnValue), {once:true}));
    dialog.showModal();
    if (await decision !== 'replace') return announce('已保留当前工作');
}
const response = await fetch('/example');
if (!response.ok) throw Error('载入示例失败，请重试');
docs = await response.json();
el('raw').value = ''; el('file').value = ''; updatePending();el('aim').value='梳理发热与检验变化，讨论术前准备';images=[];el('pics').replaceChildren();dirty();showDocs();announce('已载入合成材料，请复核')})
action('supp',()=>append('护理',{text:'住院第3天\n16:00 首次给药，用药：抗感染方案B。'}))
function hasPending() { return !!(el('raw').value.trim() || el('file').files.length); }
function updatePending() {
    el('extract').textContent = hasPending() ? '添加并查看复核内容 →' : '确认资料，下一步 →';
}
el('raw').oninput = updatePending;
el('file').onchange = updatePending;
async function addPending(){const file=el('file').files[0];let data={text:el('raw').value};if(file)data=file.name.toLowerCase().endsWith('.pdf')?{pdf:await base(file)}:{text:await file.text()};if(!data.pdf&&!data.text.trim())throw Error('尚未添加：请先在左侧粘贴记录或选择 TXT / PDF 文件，也可点击「体验演示病例」');await append(el('kind').value,data);el('file').value='';el('raw').value=file ? el('raw').value : '';updatePending()}
action('insert',addPending)
function base(file){return new Promise((ok,no)=>{const r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=no;r.readAsDataURL(file)})}
action('pic',async()=>{const f=el('pic').files[0];if(!f)return;const img=await createImageBitmap(f);if(img.width*img.height>20000000)throw Error('图片过大');const c=node('canvas',el('pics'));c.width=img.width;c.height=img.height;const ctx=c.getContext('2d');ctx.drawImage(img,0,0);images.push(c);let start;c.onclick=e=>{const r=c.getBoundingClientRect(),x=(e.clientX-r.left)*c.width/r.width,y=(e.clientY-r.top)*c.height/r.height;if(start){ctx.fillStyle='black';ctx.fillRect(start.x,start.y,x-start.x,y-start.y);start=null;dirty()}else start={x,y}};dirty();announce('图片已添加，请点击两个对角遮蔽身份信息。','success')},'onchange')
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
    announce(message, 'error');
    dialog.showModal();
    return false;
}

function requireReview(id, message) {
    return el(id).checked || showIssue('请先完成复核', message, el(id));
}
action('extract',async()=>{if(hasPending()) return addPending();if (!requireReview('safe', '请先核对所有文本和图片中的身份信息，勾选复核框后再继续。')) return;if(facts.length){goStep(2);return}facts=(await api('extract',{documents:docs,reviewed:el('safe').checked})).facts;clearPlan();showFacts();goStep(2);announce('已整理 '+facts.length+' 条原文事实，请核对并生成汇报。','success')})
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
    const nextPlan = await api('plan', {
        facts, scene: el('scene').value, purpose: el('aim').value,
        minutes: +el('minutes').value, cutoff, focus: el('focus').value,
        audience: el('aud').value, instruction
    });
    previousDraft = plan ? {plan, builtSettings, index: currentSlide} : null;
    plan = nextPlan;
    currentSlide = 0;
    builtSettings = settings();
    refreshSettings();
    el('restoreDraft').hidden = !previousDraft;
    el('approved').checked = false;
    preview();
    goStep(3);
    announce(stepHints[2]);
}
action('build',()=>build(''));action('rev', () => {
    const field = el('instruction');
    if (!field.value.trim()) return showIssue('缺少调整要求', '请输入希望调整的内容，例如「把检验提前」。', field);
    if (/^把?检验提前[。！]?$/.test(field.value.trim())) return promoteLab();
    return build(field.value.trim());
});settingsIds.forEach(id=>el(id).oninput=refreshSettings);el('safe').onchange=()=>{if(!el('safe').checked)dirty()}
action('save',async()=>{
    if (!plan) throw Error('请先生成汇报');
    const index = plan.slides.findIndex(slide => !slide.title.trim());
    if (index >= 0) {
        selectSlide(index);
        return showIssue('缺少幻灯片标题', '请补充第 ' + (index + 1) + ' 页的标题后再导出。',
            el('slides').children[index].querySelector('input'));
    }
    if (!requireReview('approved', '请核对最终幻灯片内容和图片，勾选复核框后再导出。')) return;const b=await api('export',{plan,facts,documents:docs,template:el('pptTemplate').value||undefined,approved:el('approved').checked,images:images.map(c=>c.toDataURL('image/png').split(',')[1])},true);const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='病例汇报.pptx';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);announce('已导出可编辑 PPTX','success')})


let currentSlide=0;
function goStep(step){
 if(step===2&&!facts.length){return showIssue('病例尚未整理','请先添加资料、核对身份信息，再点击「确认资料，下一步」。',el('extract'))}
 if(step===3&&!plan){return showIssue('尚无可预览的汇报',facts.length?'请在汇报设置中生成汇报。':'请先添加并复核资料，再生成汇报。',document.querySelector('.step.active'))}
 announce(stepHints[step-1]);
 document.querySelectorAll('.screen').forEach((s,i)=>s.hidden=i+1!==step);
 document.querySelectorAll('.step').forEach(b=>{b.classList.toggle('active',+b.dataset.step===step);b.setAttribute('aria-current',+b.dataset.step===step?'step':'false')});
}
document.querySelectorAll('[data-step],[data-go]').forEach(b=>b.onclick=()=>goStep(+(b.dataset.step||b.dataset.go)));
document.querySelectorAll('[data-scene]').forEach(b=>b.onclick=()=>{el('scene').value=b.dataset.scene;refreshSettings();document.querySelectorAll('[data-scene]').forEach(c=>c.classList.toggle('selected',b===c))});
function selectSlide(index){const cards=[...el('slides').children];currentSlide=Math.max(0,Math.min(index,cards.length-1));cards.forEach((c,i)=>c.hidden=i!==currentSlide);[...el('thumbs').children].forEach((b,i)=>b.classList.toggle('selected',i===currentSlide));el('slideCount').textContent=(currentSlide+1)+' / '+cards.length+' · '+(plan.slides[currentSlide]?.title || '');
 el('earlier').disabled=currentSlide===0;
 el('later').disabled=currentSlide===cards.length-1;
 el('undoOrder').hidden=lastOrder?.deck!==plan;
 [...el('thumbs').children].forEach((button,i)=>button.setAttribute('aria-pressed',String(i===currentSlide)));
 el('prev').disabled=currentSlide===0;el('next').disabled=currentSlide===cards.length-1}
el('prev').onclick=()=>selectSlide(currentSlide-1);el('next').onclick=()=>selectSlide(currentSlide+1);
let lastOrder = null;
function movePage(from, to) {
    if (to < 0 || to >= plan.slides.length || from === to) return;
    lastOrder = {deck: plan, slides: [...plan.slides], index: currentSlide};
    const [slide] = plan.slides.splice(from, 1);
    plan.slides.splice(to, 0, slide);
    currentSlide = to;
    el('approved').checked = false;
    preview();
    announce('页序已更新，可撤销');
}
function isLabPage(slide) {
    return slide.ids.length > 0 && slide.ids.every(id => facts.find(f => f.id === id)?.group === '检验');
}
function promoteLab() {
    const index = plan.slides.findIndex(isLabPage);
    if (index < 0) return announce('当前汇报没有独立检验页');
    if (index <= 1) return announce('检验页已在前面');
    movePage(index, 1);
}
el('quick').onclick = promoteLab;
el('earlier').onclick = () => movePage(currentSlide, currentSlide - 1);
el('later').onclick = () => movePage(currentSlide, currentSlide + 1);
el('undoOrder').onclick = () => {
    if (lastOrder?.deck !== plan) return;
    plan.slides = lastOrder.slides;
    currentSlide = lastOrder.index;
    lastOrder = null;
    el('approved').checked = false;
    preview();
    announce('已恢复上一次页序');
};

el('restoreDraft').onclick = () => {
    if (!previousDraft) return;
    plan = previousDraft.plan;
    builtSettings = previousDraft.builtSettings;
    settingsIds.forEach((id,i) => el(id).value = builtSettings[i]);
    document.querySelectorAll('[data-scene]').forEach(b => b.classList.toggle('selected', b.dataset.scene === el('scene').value));
    currentSlide = previousDraft.index;
    previousDraft = null;
    el('restoreDraft').hidden = true;
    el('approved').checked = false;
    refreshSettings();
    preview();
    announce('已恢复上一稿及其汇报设置');
};
const theater = el('showDeck');
function projectPage(index) {
    selectSlide(index);
    const slide = plan.slides[currentSlide];
    el('showTitle').textContent = slide.title;
    const content = el('showContent');
    content.replaceChildren();
    if (isLabPage(slide)) {
        for (const chart of plan.charts) {
            const series = node('section', content);
            node('h2', series, chart.name + '（' + chart.unit + '）');
            const points = node('div', series);
            points.className = 'projected-points';
            chart.values.forEach((value, i) => {
                const point = node('div', points);
                node('strong', point, value + ' ' + chart.unit);
                node('small', point, chart.labels[i]);
            });
        }
    }
    let evidence = content;
    if (isLabPage(slide) && content.childElementCount) {
        evidence = node('details', content);
        evidence.className = 'projection-sources';
        node('summary', evidence, '查看检验原句（' + slide.ids.length + ' 条）');
    }
    for (const id of slide.ids) {
        const fact = facts.find(f => f.id === id);
        if (!fact) continue;
        const row = node('div', evidence);
        row.className = 'projection-row';
        if (fact.time) node('small', row, fact.time);
        node('p', row, [fact.status, fact.quote].filter(Boolean).join(' · '));
        if (evidence !== content) node('small', row, '资料 ' + fact.doc + ' · 第 ' + fact.line + ' 行');
    }
    for (const note of slide.notes.filter(Boolean)) node('p', content, note);
    theater.querySelector('article').scrollTop = 0;
    el('showPage').selectedIndex = currentSlide;
    el('showPrev').disabled = currentSlide === 0;
    el('showNext').disabled = currentSlide === plan.slides.length - 1;
}
el('present').onclick = () => {
    const menu = el('showPage');
    menu.replaceChildren();
    plan.slides.forEach((slide, i) => node('option', menu, (i + 1) + ' / ' + plan.slides.length + ' · ' + slide.title));
    menu.onchange = () => projectPage(menu.selectedIndex);
    projectPage(currentSlide);
    theater.showModal();
    if (document.fullscreenEnabled) theater.requestFullscreen().catch(() => {});
};
el('showPrev').onclick = () => projectPage(currentSlide - 1);
el('showNext').onclick = () => projectPage(currentSlide + 1);
el('showExit').onclick = () => theater.close();
theater.onkeydown = event => {
    if (event.key === 'Escape') {
        event.preventDefault();
        theater.close();
    } else if (event.target !== el('showPage') && ['ArrowLeft','ArrowRight'].includes(event.key)) {
        event.preventDefault();
        projectPage(currentSlide + (event.key === 'ArrowRight' ? 1 : -1));
    }
};
theater.onclose = () => {
    if (document.fullscreenElement === theater) document.exitFullscreen().catch(() => {});
    el('present').focus();
};
