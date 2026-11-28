import hashlib
import re
from providers.model import infer

GROUPS = {
 "会诊":["会诊","讨论目的"], "诊断":["入院诊断","初步诊断"], "病史":["主诉","现病史","既往史","过敏史","手术史","查体","体格检查"],
 "影像检查":["MR","CT","超声","影像","X线","磁共振","病理"],
 "检验":["检验","化验","血红蛋白","Hb","肌酐","PSA","凝血","肾小球"],
 "处置":["医嘱","给药","调整","换用","停用","拟行","执行","用药"], "病情":["发热","呕吐","体温","并发","梗阻","栓塞"]}
DATE = r"住院第\s*\d+\s*天|\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}日?"
def redact(s):
    for pattern in [r"(?:患者姓名|姓名|住院号|床号|身份证号?|电话|联系方式|病案号|床位|地址)[：:\s]*[^，。；;、\s]+",r"(?<!\d)(?:\d{17}[\dXx]|1[3-9]\d{9})(?!\d)"]:
        s = re.sub(pattern,"〔已遮蔽〕",s)
    return s

def source_facts(docs):
    facts = []
    for idx,d in enumerate(docs):
        day = ""
        for line,raw in enumerate(d["text"].splitlines(),1):
            for q in re.split(r"(?<=[。；;])|[，,](?=拟|已开立|已给药)",raw):
                q=q.strip()
                if not q: continue
                prefix=re.match(DATE,q)
                if prefix: day=prefix[0]
                if re.fullmatch(DATE,q): continue
                group=next((g for g,words in GROUPS.items() if any(w in q for w in words)), "病情")
                status=""
                if group in ("处置","病情") and re.search("拟|计划|考虑",q) and re.search("药|方案|手术|治疗|行|输注",q): status="拟行"
                elif re.search("已执行|首次给药|已给药|已输注",q) and not re.search("未|暂缓|取消",q): status="执行有记录"
                elif re.search("已开立|开立医嘱",q) and not re.search("未|取消|暂缓",q): status="已开立"
                elif group=="处置": status="待核实"
                event_day=day
                if "昨" in q and re.fullmatch(r"住院第\d+天",day):
                    event_day="住院第%d天"%(int(re.search(r"\d+",day)[0])-1) if group=="病情" else day
                fid=hashlib.sha256(f"{idx}/{line}/{q}".encode()).hexdigest()[:16]
                facts.append(dict(id=fid,group=group,quote=q,kind=d["kind"],doc=idx+1,line=line,time=event_day,record_time=day,status=status))
                key=re.search(r"(?:措施|用药)[：:]([^，,。；;\s]+)",q)
                facts[-1]["treatment_key"]=key[1] if key else None
    return facts

def extract(docs):
    facts = source_facts(docs)
    result=infer("按句分类。输出 JSON {groups:{事实ID:类别}}。类别为 "+",".join(GROUPS), facts)
    if result is not None and not isinstance(result.get("groups"), dict):
        from providers.model import ModelError
        raise ModelError("病例模型需返回 groups 对象")
    if result:
        for f in facts:
            category=result.get("groups",{}).get(f["id"])
            if isinstance(category, str) and category in GROUPS: f["group"]=category
    return facts

