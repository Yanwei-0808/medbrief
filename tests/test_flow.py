import json
import unittest
import os
from unittest.mock import patch
from io import BytesIO
from pptx import Presentation
from server import ROOT,process

@patch.dict(os.environ, {'MEDBRIEF_PROVIDER':'rules'})
class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.docs=json.loads((ROOT/"examples/synthetic.json").read_text(encoding="utf8"))
    def facts(self):
        return process("/api/extract",{"documents":self.docs,"reviewed":True})["facts"]
    def test_review(self):
        self.assertNotIn("王小明",process("/api/import",{"text":"姓名：王小明，床号：99"})["text"])
        with self.assertRaises(ValueError):process("/api/extract",{"documents":self.docs})
    def test_extracts_unlabelled_admission_paragraphs(self):
        docs = [{"kind": "入院", "text": "\n".join([
            "病史陈述者：本人", "咳嗽两周", "患者两周前出现咳嗽，",
            "近日症状加重。", "高血压病史5年，", "规律随访。", "体温：36.5℃",
        ])}]
        facts = process("/api/extract", {"documents": docs, "reviewed": True})["facts"]
        fields = {f["field"]: f for f in facts if f.get("field")}
        self.assertEqual(set(fields), {"主诉", "现病史", "既往史"})
        self.assertEqual(fields["现病史"]["quote"], "患者两周前出现咳嗽，\n近日症状加重。")
        self.assertEqual((fields["既往史"]["line"], fields["既往史"]["line_end"]), (5, 6))
        plan = process("/api/plan", {"scene": "MDT", "facts": facts})
        payload = dict(documents=docs, plan=plan, facts=facts, approved=True)
        self.assertTrue(process("/api/export", payload).startswith(b"PK"))

    def test_supplement(self):
        def discussion():
            return process("/api/plan",{"scene":"MDT","facts":self.facts()})["slides"][-1]["notes"]
        self.assertTrue(any("执行情况待核实" in n for n in discussion()))
        self.docs.append({"kind":"护理","text":"住院第3天\n16:00 首次给药，用药：抗感染方案B。"})
        self.assertTrue(any("同名处置有执行记录" in n for n in discussion()))
        self.assertFalse(any("执行情况待核实" in n for n in discussion()))
    def test_outputs(self):
        facts=self.facts()
        self.assertTrue(any(f["time"]=="住院第2天" and "昨夜" in f["quote"] for f in facts))
        for scene in ("MDT","教学病例","疑难病例"):
            p=process("/api/plan",{"facts":facts,"scene":scene})
            self.assertEqual(p["charts"][0]["values"],[88,91])
            payload=dict(facts=facts,plan=p,documents=self.docs,approved=True)
            deck=Presentation(BytesIO(process("/api/export",payload)))
            self.assertTrue(any(sh.has_chart for s in deck.slides for sh in s.shapes))
            payload["approved"]=False
            with self.assertRaises(ValueError):process("/api/export",payload)

    def test_mdt_keeps_candidate_facts_out_of_the_slide_timeline(self):
        self.docs.append({"kind": "病程", "text": "\n".join([
            "住院第3天",
            *["日常记录第%d条。" % i for i in range(100)],
            *(["复查仍发热。"] * 20),
            *["记录病情：第%d次发热。" % i for i in range(30)],
        ])})
        facts = self.facts()
        plan = process("/api/plan", {"facts": facts, "scene": "MDT"})
        timeline = next(slide for slide in plan["slides"] if slide["kind"] == "timeline")
        selected = [fact for fact in facts if fact["id"] in timeline["ids"]]
        self.assertGreater(len(facts), 100)
        self.assertEqual(len(selected), 10)
        self.assertFalse(any("日常记录" in fact["quote"] for fact in selected))
        self.assertEqual(sum(fact["quote"] == "复查仍发热。" for fact in selected), 1)
        self.assertTrue(any(fact["status"] == "拟行" for fact in selected))


