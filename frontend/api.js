// The only frontend boundary for model mode, consent and workflow requests.
let demoConsent;
async function showRuntime() {
    const response = await fetch('/api/status');
    if (!response.ok) throw Error('读取服务模式失败');
    const status = await response.json();
    const panel = document.getElementById('runtime');
    const labels = {rules:'离线规则', ollama:'本机 Ollama', compatible:'外部模型 API · 合成病例演示'};
    panel.textContent = '运行模式　' + labels[status.provider] + (status.model ? ' · ' + status.model : '');
    if (status.synthetic_only) {
        const label = document.createElement('label');
        demoConsent = document.createElement('input');
        demoConsent.type = 'checkbox';
        label.append(demoConsent, ' 确认资料、汇报目的及修改指令均为合成演示内容，同意发送至配置的 API');
        panel.append(label);
    }
}
showRuntime().catch(e => document.getElementById('runtime').textContent = e.message);

async function loadTemplates() {
    const select = document.getElementById('pptTemplate');
    const response = await fetch('/api/templates');
    if (!response.ok) throw Error('读取 PPT 模板失败');
    const catalog = await response.json();
    select.replaceChildren(...catalog.options.map(({id, label}) => new Option(label, id)));
    select.value = catalog.default;
    select.disabled = false;
}

loadTemplates().catch(e => {
    const select = document.getElementById('pptTemplate');
    select.replaceChildren(new Option(e.message, ''));
});

async function api(route, data, binary=false) {
    if (route === 'extract' || route === 'plan') {
        data = {...data, synthetic_demo: demoConsent?.checked === true};
    }
    const response = await fetch('/api/' + route, {method:'POST',
        headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
    if (!response.ok) throw Error((await response.json()).error || '服务请求失败');
    return binary ? response.blob() : response.json();
}
