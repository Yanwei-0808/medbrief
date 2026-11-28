from io import BytesIO
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
import textwrap

def export(facts,plan,images):
    deck=Presentation()
    deck.slide_width,deck.slide_height=Inches(13.33), Inches(7.5)
    index={f["id"]:f for f in facts}
    def box(page,x,y,w,h,text,size,color):
        shape=page.shapes.add_textbox(*[Inches(i) for i in (x,y,w,h)])
        shape.text_frame.word_wrap=True
        p=shape.text_frame.paragraphs[0]
        p.text=text
        p.font.name="Microsoft YaHei"
        p.font.size=Pt(size)
        p.font.color.rgb=RGBColor.from_string(color)
    def page(title):
        s=deck.slides.add_slide(deck.slide_layouts[6])
        box(s,.65,.35,12,.8,title,30,"115C59")
        return s
    for s in plan["slides"]:
        if s["kind"]=="timeline" and s["ids"]:
            for j,fid in enumerate(s["ids"]):
                f=index[fid]
                for k,part in enumerate(textwrap.wrap(f["quote"],54) or [""]):
                    if j==0 and k==0 or y>5.8:
                        slide=page(s["title"])
                        y=1.4
                    dot=slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(.75), Inches(y+.09), Inches(.18), Inches(.18))
                    dot.fill.solid()
                    dot.fill.fore_color.rgb=RGBColor.from_string("176957")
                    box(slide,1.1,y,2.5,.6,f["time"] or "时间未明确",17,"176957")
                    box(slide,3.5,y,9,.95,part,19,"A03138" if f.get("highlight") else "223643")
                    box(slide,3.5,y+.85,9,.4,f"{f['status'] or f['group']}  ·  资料{f['doc']} 行{f['line']}",13,"526E60")
                    y+=1.4
            if s["notes"]:
                noteslide=page(s["title"]+" · 医生补充")
                box(noteslide,.85,1.45,11.8,5,"\n".join(s["notes"]),20,"223643")
            continue
        rows=[(n,False) for n in s["notes"] if n]
        for fid in s["ids"]:
            f=index[fid]
            lead=" · ".join(filter(None,[f["time"],f["status"]]))
            rows.append(((lead+"  " if lead else "")+f["quote"]+f' 〔资料{f["doc"]}·行{f["line"]}〕',f.get("highlight",False)))
        slide=page(s["title"])
        y=1.45
        for content,highlight in rows:
            for chunk in textwrap.wrap(content,44,break_long_words=True):
                if y>6.45:
                    slide=page(s["title"]+"（续）")
                    y=1.45
                box(slide,.85,y,11.8,.58,chunk,21,"A03138" if highlight else "223643")
                y+=.62
    for c in plan["charts"]:
        slide=page(c["name"]+"趋势（"+c["unit"]+"）")
        data=CategoryChartData()
        data.categories=c["labels"]
        data.add_series(c["name"],c["values"])
        slide.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(1), Inches(1.5), Inches(11), Inches(5),data)
    for blob in images:
        slide=page("医生选定的关键图片")
        pic=slide.shapes.add_picture(BytesIO(blob), Inches(1), Inches(1.3),height=Inches(5.6))
        if pic.width>Inches(11):
            pic.height=int(pic.height*Inches(11)/pic.width)
            pic.width=Inches(11)
    out=BytesIO()
    deck.save(out)
    return out.getvalue()

