import re
from .case import DATE, GROUPS
from renderers.ppt_master import design_guidance
from providers.model import infer, model_status, ModelError

SCENES=("MDT","教学病例","疑难病例")
MDT_LIMITS = {"入院病史与查体": 8, "入院诊断": 4, "影像及其他检查": 6,
              "检验结果": 8, "诊疗时间轴": 10, "会诊意见与待决问题": 5}
MDT_SELECTION = (
    "按汇报目的和听众编排 MDT。保留原有页，返回 "
    "{titles:[原有中间页标题], ids:{原有页标题:[候选事实ID]}}。"
    "必须保留已找到的主诉、现病史和入院诊断。优先选择与会诊有关的检查、"
    "检验、当前病情、治疗启动或调整及会诊问题。时间轴保留关键转折，"
    "省略重复查房、常规记录、无关轻微异常和文本碎片。"
    "只选该页提供的事实ID，保留拟行、开立和执行状态，不生成临床事实。"
)


def mdt_items(items, limit, focus):
    unique = {}
    for f in items:
        key = (f["time"], f["status"], re.sub(r"\s+|[。；;]+$", "", f["quote"]))
        if key not in unique or f.get("highlight"):
            unique[key] = f
    terms = [term.strip() for term in re.split("[,，、]", focus) if term.strip()]
    def priority(f):
        return (
            not (f["group"] == "诊断" or (
                f["group"] == "病史" and (f.get("field") in ("主诉", "现病史", "既往史") or
                                         re.match(r"\s*(主诉|现病史)\s*[：:]", f["quote"]))
            )),
            not f.get("highlight"),
            not any(term in f["quote"] for term in terms),
            not bool(f["status"]),
            not bool(f["time"]),
        )
    return sorted(unique.values(), key=priority)[:limit]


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
    candidates={}
    index={f["id"]:f for f in facts}
    def add(title,items=(),notes=(),kind="text"):
        if scene == "MDT" and title in MDT_LIMITS:
            limit = MDT_LIMITS[title]
            candidates[title] = mdt_items(items, limit * 3, focus)
            items = candidates[title][:limit]
            if kind == "timeline":
                items = sorted(items, key=chronology)
        sections.append(dict(title=title,ids=[f["id"] for f in items],notes=list(notes),kind=kind))
    def group(*names):
        return [f for f in facts if f["group"] in names]
    aims={"MDT":"本次会诊拟解决的问题","教学病例":"病例导入与学习问题","疑难病例":"本次复盘的诊疗难点"}
    add(aims[scene],notes=[purpose or "请医生补充汇报目的",f"{audience or scene} · {minutes} 分钟"])
    if cutoff: sections[0]["notes"].append("资料截止："+cutoff+"；未定日期的病程请核对后补入")
    history=group("病史")
    for label in ["主诉","现病史","既往史","查体"]:
        if not any(f.get("field")==label or label in f["quote"] for f in history) and not (label=="查体" and any("体格检查" in f["quote"] for f in history)):
            sections[0]["notes"].append("当前资料未能提取"+label+"，请核对入院记录。")
    add("入院病史与查体",history)
    if scene!="教学病例": add("入院诊断",group("诊断"),[] if group("诊断") else ["当前资料未能提取入院诊断，请核对入院记录。"])
    for title,g in [("影像及其他检查","影像检查"),("检验结果","检验")]:
        items=sorted(group(g),key=chronology)
        if items: add(title,items)
    events=sorted([f for f in facts if f["status"] or f["group"] in ("处置","病情")],key=chronology)
    events_for_slide=events
    if scene=="MDT":
        events_for_slide=[f for f in events if f["status"] or (
            f["time"] and any(term in f["quote"] for term in GROUPS["病情"])
        )]
    if events_for_slide: add("诊疗时间轴",events_for_slide,kind="timeline")
    if scene=="教学病例":
        add("思考与讨论",notes=["哪些表现和检查支持入院诊断？"])
        add("诊断依据与病例回顾",group("诊断","影像检查"))
    elif scene=="MDT":
        add("会诊意见与待决问题",group("会诊"),[purpose or "请医生确认本次待决问题"])
    else: add("决策回顾与经验讨论",group("会诊"),["当时掌握了哪些依据？还有哪些资料需要补充？"])
    # Model may reorder existing sections; clinical strings are rendered from source IDs.
    if instruction or model_status()["provider"] != "rules":
        movable=sections[1:-1]
        context={"要求":instruction,"场景":scene,"目的":purpose,"听众":audience,"时长":minutes,"重点":focus,"页":[s["title"] for s in movable]}
        if scene=="MDT":
            context["候选事实"]=candidates
        prompt = MDT_SELECTION if scene=="MDT" else "根据场景、目的、听众和修改要求排序中间页，返回 {titles:[原有页标题]}，保留所有页。"
        context["版式指导"]=design_guidance(scene)
        result=infer(prompt,context)
        if result is not None and not isinstance(result.get("titles"), list):
            raise ModelError("编排模型需返回 titles 数组")
        if result is not None:
            order=result["titles"]
            movable.sort(key=lambda s:order.index(s["title"]) if s["title"] in order else len(order))
            selections=result.get("ids",{})
            if scene=="MDT" and isinstance(selections,dict):
                for section in movable:
                    title=section["title"]
                    requested=selections.get(title)
                    if title not in context["候选事实"] or not isinstance(requested,list):
                        continue
                    allowed={f["id"] for f in candidates[title]}
                    selected=[fid for fid in requested if isinstance(fid,str) and fid in allowed]
                    if not selected:
                        continue
                    required=[fid for fid in section["ids"] if index[fid]["group"]=="诊断" or (
                        index[fid]["group"]=="病史" and (index[fid].get("field") or re.match(r"\s*(主诉|现病史)\s*[：:]", index[fid]["quote"]))
                    )]
                    chosen=list(dict.fromkeys(required+selected))[:MDT_LIMITS[title]]
                    section["ids"]=sorted(chosen,key=lambda fid: chronology(index[fid])) if section["kind"]=="timeline" else chosen
        else:
            terms=[t for t in ["时间轴","病史","诊断","检验","检查","影像","会诊"] if t in instruction]
            if not terms: raise ValueError("离线修改支持“把检验提前”等页序指令，也可在预览中直接编辑。")
            movable.sort(key=lambda s:not any(t in s["title"] for t in terms))
        sections[1:-1]=movable
    if scene=="MDT":
        visible_events=next((s["ids"] for s in sections if s["kind"]=="timeline"),[])
        notes=sections[-1]["notes"]
        for f in (index[fid] for fid in visible_events):
            if f["status"] not in ("拟行","已开立","待核实"): continue
            key=f.get("treatment_key")
            evidence=[e for e in events if key and e.get("treatment_key")==key
                      and e["status"]=="执行有记录" and chronology(e)>=chronology(f)]
            if f["status"]!="待核实" and len(evidence)==1 and sum(e.get("treatment_key")==key and e["status"]==f["status"] for e in events)==1:
                e=evidence[0]
                notes.append(f"同名处置有执行记录，请核对：{key}（资料{e['doc']}·行{e['line']}）")
            else:
                notes.append(f"执行情况待核实：{f['quote']}")
    appendix=[]
    if scene!="MDT" and (focus or minutes<=5):
        index={f["id"]:f for f in facts}
        for s in sections:
            if s["title"] not in ("检验结果","影像及其他检查"): continue
            ordered=sorted(s["ids"],key=lambda i:not (index[i].get("highlight") or (focus and focus in index[i]["quote"])))
            limit=2 if minutes<=5 else 5
            s["ids"]=ordered[:limit]
            if ordered[limit:]: appendix.append(dict(title="附录 · "+s["title"],ids=ordered[limit:],notes=[],kind="text"))
    selected={fid for section in sections+appendix for fid in section["ids"]}
    return {"scene":scene,"slides":sections+appendix,"charts":trends([index[fid] for fid in index if fid in selected]),"focus":focus}

