import re
from .case import DATE
from providers.model import infer, model_status, ModelError

SCENES=("MDT","教学病例","疑难病例")
def chronology(f):
    t=f["time"]
    numbers=[int(n) for n in re.findall(r"\d+",t)]
    return (0 if len(numbers)==3 else 1, numbers or [999999],f["doc"],f["line"])

def trends(facts):
    series={}
    for f in facts:
        sample=re.search(r"采样(?:时间)?[：:\s]*("+DATE+r")",f["quote"])
        value=re.search(r"(血红蛋白|Hb|肌酐|PSA|体温)\s*[：:]?\s*(\d+(?:\.\d+)?)\s*(g/L|mg/L|μmol/L|umol/L|ng/mL|℃)",f["quote"])
        if sample and value:
            name,v,unit=value.groups()
            k=("血红蛋白" if name=="Hb" else name,unit)
            series.setdefault(k,{}).setdefault(sample[1],set()).add(float(v))
    charts=[]
    for (name,unit),samples in series.items():
        if len(samples)>1 and all(len(v)==1 for v in samples.values()) and len({t.startswith("住院") for t in samples})==1:
            points=sorted(samples,key=lambda t:chronology({"time":t,"doc":0,"line":0}))
            charts.append(dict(name=name,unit=unit,labels=points,values=[next(iter(samples[t])) for t in points]))
    return charts

def plan(facts,scene,purpose,instruction="",minutes=8,focus="",audience="",cutoff=""):
    if scene not in SCENES: raise ValueError("未知场景")
    if cutoff:
        if not re.fullmatch(DATE,cutoff): raise ValueError("截止时间请用住院第N天或年月日")
        limit=chronology(dict(time=cutoff,doc=0,line=0))[:2]
        eligible=[]
        for f in facts:
            t=f["record_time"] or f["time"]
            if not t and f["kind"]=="入院":
                eligible.append(f)
            elif t and chronology(dict(time=t,doc=0,line=0))[0]==limit[0] and chronology(dict(time=t,doc=0,line=0))[:2]<=limit:
                eligible.append(f)
        facts=eligible
    sections=[]
    def add(title,items=(),notes=(),kind="text"):
        sections.append(dict(title=title,ids=[f["id"] for f in items],notes=list(notes),kind=kind))
    def group(*names):
        return [f for f in facts if f["group"] in names]
    aims={"MDT":"本次会诊拟解决的问题","教学病例":"病例导入与学习问题","疑难病例":"本次复盘的诊疗难点"}
    add(aims[scene],notes=[purpose or "请医生补充汇报目的",f"{audience or scene} · {minutes} 分钟"])
    if cutoff: sections[0]["notes"].append("资料截止："+cutoff+"；未定日期的病程请核对后补入")
    history=group("病史")
    for label in ["主诉","现病史","既往史","查体"]:
        if not any(label in f["quote"] for f in history) and not (label=="查体" and any("体格检查" in f["quote"] for f in history)):
            sections[0]["notes"].append(label+"待补充")
    add("入院病史与查体",history)
    if scene!="教学病例": add("入院诊断",group("诊断"),[] if group("诊断") else ["诊断待确认"])
    for title,g in [("影像及其他检查","影像检查"),("检验结果","检验")]:
        items=sorted(group(g),key=chronology)
        if items: add(title,items)
    events=sorted([f for f in facts if f["status"] or f["group"] in ("处置","病情")],key=chronology)
    if events: add("诊疗时间轴",events,kind="timeline")
    if scene=="教学病例":
        add("思考与讨论",notes=["哪些表现和检查支持入院诊断？"])
        add("诊断依据与病例回顾",group("诊断","影像检查"))
    elif scene=="MDT":
        notes=[purpose or "请医生确认本次待决问题"]
        for f in events:
            if f["status"] not in ("拟行","已开立"): continue
            key=f.get("treatment_key")
            evidence=[e for e in events if key and e.get("treatment_key")==key
                      and e["status"]=="执行有记录" and chronology(e)>=chronology(f)]
            if len(evidence)==1 and sum(e.get("treatment_key")==key and e["status"]==f["status"] for e in events)==1:
                e=evidence[0]
                notes.append(f"同名处置有执行记录，请核对：{key}（资料{e['doc']}·行{e['line']}）")
            else:
                notes.append(f"执行情况待核实：{f['quote']}")
        add("会诊意见与待决问题",group("会诊"),notes)
    else: add("决策回顾与经验讨论",group("会诊"),["当时掌握了哪些依据？还有哪些资料需要补充？"])
    # Model may reorder existing sections; clinical strings are rendered from source IDs.
    if instruction or model_status()["provider"] != "rules":
        movable=sections[1:-1]
        result=infer("根据场景、目的、听众和修改要求排序中间页，返回 {titles:[原有页标题]}，保留所有页。",{"要求":instruction,"场景":scene,"目的":purpose,"听众":audience,"时长":minutes,"重点":focus,"页":[s["title"] for s in movable]})
        if result is not None and not isinstance(result.get("titles"), list):
            raise ModelError("编排模型需返回 titles 数组")
        if result is not None:
            order=result["titles"]
            movable.sort(key=lambda s:order.index(s["title"]) if s["title"] in order else len(order))
        else:
            terms=[t for t in ["时间轴","病史","诊断","检验","检查","影像","会诊"] if t in instruction]
            if not terms: raise ValueError("离线修改支持“把检验提前”等页序指令，也可在预览中直接编辑。")
            movable.sort(key=lambda s:not any(t in s["title"] for t in terms))
        sections[1:-1]=movable
    appendix=[]
    if focus or minutes<=5:
        index={f["id"]:f for f in facts}
        for s in sections:
            if s["title"] not in ("检验结果","影像及其他检查"): continue
            ordered=sorted(s["ids"],key=lambda i:not (index[i].get("highlight") or (focus and focus in index[i]["quote"])))
            limit=2 if minutes<=5 else 5
            s["ids"]=ordered[:limit]
            if ordered[limit:]: appendix.append(dict(title="附录 · "+s["title"],ids=ordered[limit:],notes=[],kind="text"))
    return {"slides":sections+appendix,"charts":trends(facts),"focus":focus}

