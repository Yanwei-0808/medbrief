import base64
from io import BytesIO
from PIL import Image
from backend.pdf_utils import extract_pdf_bytes
from agents.case import extract, redact, source_facts
from agents.plan import plan, trends
from renderers.pptx import export
from providers.model import require_demo_consent

def process(path,b):
    if path in ("/api/extract", "/api/plan"):
        require_demo_consent(b)
    if path=="/api/import":
        if b.get("pdf"):
            text=extract_pdf_bytes(base64.b64decode(b["pdf"]))
            if not text.strip(): raise ValueError("扫描件无文本层，请先在本地 OCR 并核对")
        else: text=b["text"]
        return {"text":redact(text)}
    if path=="/api/extract":
        if b.get("reviewed") is not True: raise ValueError("请先复核脱敏材料")
        docs=b["documents"]
        if not docs or not any(d["text"].strip() for d in docs): raise ValueError("请添加病例资料")
        return {"facts":extract([dict(kind=d["kind"],text=redact(d["text"])) for d in docs])}
    if path=="/api/charts":
        return {"charts":trends(b["facts"])}
    if path=="/api/plan":
        minutes = b.get("minutes", 8)
        if type(minutes) is not int or not 1 <= minutes <= 90:
            raise ValueError("汇报时长须为 1 至 90 的整数分钟")
        return plan(b["facts"],b["scene"],b.get("purpose",""),b.get("instruction",""),b.get("minutes",8),b.get("focus",""),b.get("audience",""),b.get("cutoff",""))
    if path=="/api/export":
        if b.get("approved") is not True: raise ValueError("正式导出需要审核")
        facts=b["facts"]
        docs=b["documents"]
        sources = {f["id"]: f for f in source_facts(docs)}
        fixed = ("doc", "line", "line_end", "field", "kind", "quote", "time", "record_time", "status", "treatment_key")
        for fact in facts:
            source = sources.get(fact["id"])
            if source is None or any(fact.get(k) != source.get(k) for k in fixed) or redact(fact["quote"]) != fact["quote"]:
                raise ValueError("事实或执行状态与复核资料不一致，请重新整理")
        deck=b["plan"].copy()
        selected={i for s in deck["slides"] for i in s["ids"]}
        if not selected.issubset({f["id"] for f in facts}):
            raise ValueError("页面引用了不存在的事实")
        deck["charts"]=trends([f for f in facts if f["id"] in selected])
        for s in deck["slides"]:
            for v in [s["title"],*s["notes"]]:
                if redact(v)!=v: raise ValueError("页面有疑似身份信息，请复核")
        blobs=[]
        for item in b.get("images",[]):
            img=Image.open(BytesIO(base64.b64decode(item)))
            if img.width*img.height>20000000: raise ValueError("图片过大")
            out=BytesIO()
            img.convert("RGB").save(out,format="PNG")
            blobs.append(out.getvalue())
        return export(facts,deck,blobs,b.get("template"))
    raise ValueError("未知接口")

