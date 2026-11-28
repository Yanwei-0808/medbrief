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


