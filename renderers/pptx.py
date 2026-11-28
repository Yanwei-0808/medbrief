from io import BytesIO
from .ppt_master import draw_header, STYLES
from .templates import BUILTIN, CUSTOM, COVER_TITLES, HospitalDeck, hospital_templates, remove_example_slides
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from .body_layout import BodyLayout, Evidence
import os
import re

def export(facts,plan,images,template_id=None):
    scene = plan.get("scene")
    title = COVER_TITLES.get(scene, "病例汇报")
    configured = os.getenv("MEDBRIEF_PPTX_TEMPLATE")
    choice = (CUSTOM if configured else BUILTIN) if template_id is None else template_id
    hospital = None
    if choice in (BUILTIN, CUSTOM):
        if choice == CUSTOM and not configured:
            raise ValueError("服务器模板尚未配置")
        deck = Presentation(configured) if choice == CUSTOM else Presentation()
        if choice == CUSTOM:
            if abs(deck.slide_width / deck.slide_height - 16 / 9) > .02:
                raise ValueError("服务器自定义模板需为 16:9")
            remove_example_slides(deck)
        deck.slide_width, deck.slide_height = Inches(13.33), Inches(7.5)
        blank_layout = next((layout for layout in deck.slide_layouts
                             if layout.name in ("空白", "空白页", "Blank")), None)
        if blank_layout is None:
            blank_layout = min(deck.slide_layouts, key=lambda layout: len(layout.placeholders))
    else:
        option = hospital_templates().get(choice) if isinstance(choice, str) else None
        if option is None:
            raise ValueError("所选 PPT 模板不可用")
        hospital = HospitalDeck(option, title)
        deck = hospital.deck

    # The existing page recipes share one content grid. Fit that grid inside the
    # source template's body placeholder before creating native PowerPoint objects.
    left, top, width, height = hospital.area if hospital else (.75, 1.4, 11.8, 5.37)
    scale_x, scale_y = width / 11.8, height / 5.37
    accent, muted, stripe = ("205493", "495C70", "EEF3F9") if hospital else ("176957", "526E60", "EEF5F3")
    body = BodyLayout((left, top, width, height), deck.slide_height.inches / 7.5, accent, muted, stripe)

    def bounds(x, y, w, h):
        return (Inches(left + (x - .75) * scale_x), Inches(top + (y - 1.4) * scale_y),
                Inches(w * scale_x), Inches(h * scale_y))

    def page(title):
        if hospital:
            return hospital.page(title)
        s=deck.slides.add_slide(blank_layout)
        draw_header(s,title)
        body.text(s,54,506,288,17,["病例汇报"],10,muted)
        body.text(s,846,506,58,17,[str(len(deck.slides))],10,muted)
        return s
    if not hospital and scene in STYLES:
        cover = deck.slides.add_slide(blank_layout)
        draw_header(cover, title, "医汇智呈 · 病例汇报")
    index = {f["id"]: f for f in facts}
    for section in plan["slides"]:
        title = section["title"]
        timeline = section["kind"] == "timeline"
        table = title in ("影像及其他检查", "检验结果") and section["ids"] and not section["notes"]
        records = []
        for fid in section["ids"]:
            f = index[fid]
            time = f["time"] or "时间未明确"
            end = f.get("line_end", f["line"])
            span = f"{f['line']}–{end}" if end > f["line"] else str(f["line"])
            source = f"资料{f['doc']} · 行{span}"
            label = time if timeline or table else f.get("field") or " · ".join(filter(None, (f["time"], f["status"])))
            quote = f["quote"]
            heading = re.match(r"^(主诉|现病史|既往史|查体|体格检查|入院诊断)[：:]\s*(?=\S)", quote)
            if timeline:
                source = f"{f['status'] or f['group']} · {source}"
            elif heading and not table:
                label = heading[1]
                quote = quote[heading.end():]
                source = " · ".join(filter(None, (f["time"], f["status"], source)))
            records.append(Evidence(label, quote, source, f.get("highlight", False)))
        notes = [Evidence("", note) for note in section["notes"] if note]
        if len(notes) >= 2 and not records and re.fullmatch(r"[^\n]{1,60} · \d+ 分钟", notes[1].text):
            notes[0].source = notes.pop(1).text
        if table:
            body.table(page, title, records)
        elif timeline and records:
            body.evidence(page, title, records, timeline=True)
            if notes:
                body.evidence(page, title+" · 医生补充", notes)
        else:
            body.evidence(page, title, notes + records)
    for c in plan["charts"]:
        slide=page(c["name"]+"趋势（"+c["unit"]+"）")
        data=CategoryChartData()
        data.categories=c["labels"]
        data.add_series(c["name"],c["values"])
        chart = slide.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, *bounds(1, 1.5, 11, 5), data).chart
        chart.has_legend = False
        chart.has_title = False
        for axis in (chart.category_axis, chart.value_axis):
            axis.tick_labels.font.size = Pt(17 * body.scale)
        series = chart.series[0]
        series.format.line.color.rgb = RGBColor.from_string(accent)
        series.format.line.width = Pt(2.5 * body.scale)
        if len(c["values"]) <= 8:
            chart.plots[0].has_data_labels = True
            chart.plots[0].data_labels.show_value = True
            chart.plots[0].data_labels.font.size = Pt(19 * body.scale)
    for blob in images:
        slide=page("医生选定的关键图片")
        x, y, max_width, max_height = bounds(1, 1.45, 11, 5.25)
        pic=slide.shapes.add_picture(BytesIO(blob), x, y, height=max_height)
        if pic.width > max_width:
            pic.height = int(pic.height * max_width / pic.width)
            pic.width = max_width
        pic.left = x + (max_width - pic.width) // 2
        pic.top = y + (max_height - pic.height) // 2
    if hospital:
        hospital.finish()
    out=BytesIO()
    deck.save(out)
    return out.getvalue()

