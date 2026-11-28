// Editing a slide updates the clinical series using the same calculation as export.
function preview() {
    const container = el('slides');
    container.replaceChildren();
    el('thumbs').replaceChildren();el('chartSummary').replaceChildren();
    const byId = new Map(facts.map(fact => [fact.id, fact]));
    for (const slide of plan.slides) {
        const card = node('article', container);
        const index=plan.slides.indexOf(slide);
        const number = String(index + 1).padStart(2, '0');
        const thumb = node('button', el('thumbs'), number);
        thumb.title = slide.title;
        thumb.setAttribute('aria-label', number + ' ' + slide.title);
        thumb.draggable = true;
        thumb.onclick = () => selectSlide(index);
        thumb.ondragstart = event => {
            event.dataTransfer.setData('application/x-medbrief-slide', String(index));
            event.dataTransfer.effectAllowed = 'move';
        };
        thumb.ondragover = event => {
            if (event.dataTransfer.types.includes('application/x-medbrief-slide')) event.preventDefault();
        };
        thumb.ondrop = event => {
            event.preventDefault();
            const value = event.dataTransfer.getData('application/x-medbrief-slide');
            if (!value) return;
            const from = Number(value);
            if (!Number.isInteger(from) || from < 0 || from >= plan.slides.length || from === index) return;
            const [moved] = plan.slides.splice(from, 1);
            plan.slides.splice(index, 0, moved);
            currentSlide = index;
            el('approved').checked = false;
            preview();
            announce('页序已更新');
        };
        const title = node('input', card);
        title.type = 'text';
        title.value = slide.title;
        title.oninput = () => {
            slide.title = title.value;
            thumb.title = title.value;
            thumb.setAttribute('aria-label', number + ' ' + title.value);
            el('approved').checked = false;
        };
        for (const id of slide.ids) {
            const fact = byId.get(id);
            const details = node('details', card);
            node('summary', details, [fact.time, fact.status, fact.quote].filter(Boolean).join(' · '));
            node('small', details, '资料 ' + fact.doc + ' · ' + fact.kind + ' · 行 ' + fact.line);
            node('button', details, '从本页移除').onclick = async () => {
                const main = document.querySelector('main');
                main.inert = true;
                try {
                    const remaining = new Set(plan.slides.flatMap(page =>
                        page === slide ? page.ids.filter(key => key !== id) : page.ids));
                    const result = await api('charts', {facts: facts.filter(f => remaining.has(f.id))});
                    slide.ids = slide.ids.filter(key => key !== id);
                    plan.charts = result.charts;
                    el('approved').checked = false;
                    preview();
                } catch (error) {
                    announce(error.message);
                } finally {
                    main.inert = false;
                }
            };
        }
        const notes = node('textarea', card);
        notes.placeholder = '医生补充 / 讨论问题';
        notes.value = slide.notes.join('\n');
        notes.oninput = () => {
            slide.notes = notes.value.split('\n');
            el('approved').checked = false;
        };
    }
    for (const chart of plan.charts) {
        const points = chart.labels.map((label, i) => label + ' ' + chart.values[i]);
        node('p', el('chartSummary'), chart.name + '（' + chart.unit + '） ' + points.join(' → '));
    }
    selectSlide(currentSlide);
}
