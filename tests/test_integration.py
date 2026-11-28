import json
import os
import unittest
from io import BytesIO
from unittest.mock import patch

from server import ROOT, process
from providers.model import ModelError
from pptx import Presentation
from renderers.templates import COVER_TITLES, hospital_templates


class IntegrationTest(unittest.TestCase):
    def setUp(self):
        self.docs = json.loads((ROOT / "examples/synthetic.json").read_text(encoding="utf8"))
        env = patch.dict(os.environ, {"MEDBRIEF_PROVIDER": "rules"})
        env.start()
        self.addCleanup(env.stop)

    def test_export_rechecks_treatment_status(self):
        facts = process("/api/extract", {"documents": self.docs, "reviewed": True})["facts"]
        deck = process("/api/plan", {"scene": "MDT", "facts": facts})
        next(f for f in facts if f["status"] == "拟行")["status"] = "执行有记录"
        with self.assertRaisesRegex(ValueError, "执行状态"):
            process("/api/export", dict(plan=deck, facts=facts, documents=self.docs, approved=True))

    def test_negative_order_and_partial_series(self):
        facts = process("/api/extract", {"reviewed": True, "documents": self.docs + [
            {"kind": "病程", "text": "未开立医嘱。"}]})["facts"]
        self.assertNotEqual(facts[-1]["status"], "已开立")
        labs = [f for f in facts if f["group"] == "检验"]
        self.assertEqual(len(process("/api/charts", {"facts": labs})["charts"]), 1)
        self.assertEqual(process("/api/charts", {"facts": labs[:1]})["charts"], [])

    @patch.dict(os.environ, {"MEDBRIEF_PROVIDER": "compatible", "MEDBRIEF_MODEL":"demo",
                             "MEDBRIEF_API_KEY":"fixture", "MEDBRIEF_API_BASE":"https://demo.invalid/v1"})
    @patch("providers.model.build_opener")
    def test_model_transport_and_consent(self, builder):
        request = dict(documents=self.docs, reviewed=True)
        with self.assertRaisesRegex(ValueError, "合成"):
            process("/api/extract", request)
        with self.assertRaisesRegex(ValueError, "合成"):
            process("/api/plan", {"facts": [], "scene": "MDT"})
        builder.assert_not_called()
        def response(content):
            message = {"content": json.dumps(content)}
            return BytesIO(json.dumps({"choices":[{"message": message}]}).encode())
        transport = builder.return_value.open
        transport.side_effect = [
            response({"groups": {}, "quote": "模型改写"}),
            response({"titles": ["模型新增页", "检验结果", "检验结果", 42],
                      "ids": {"检验结果": ["无效事实"], "会诊意见与待决问题": ["无效事实"]},
                      "notes": ["模型新增意见"]}),
            response({}),
        ]
        facts = process("/api/extract", dict(request, synthetic_demo=True))["facts"]
        params = dict(facts=facts, scene="MDT", synthetic_demo=True)
        plan = process("/api/plan", params)
        self.assertEqual(plan["slides"][1]["title"], "检验结果")
        self.assertEqual(sum(s["title"] == "检验结果" for s in plan["slides"]), 1)
        self.assertFalse(any(s["title"] == "模型新增页" or "模型新增意见" in s["notes"] for s in plan["slides"]))
        self.assertTrue(plan["slides"][1]["ids"])
        for call in transport.call_args_list:
            sent = call.args[0]
            self.assertEqual(sent.full_url,"https://demo.invalid/v1/chat/completions")
            self.assertEqual(sent.get_header("Authorization"),"Bearer fixture")
            self.assertEqual(json.loads(sent.data)["model"], "demo")
        with self.assertRaises(ModelError):
            process("/api/plan", params)

    def test_unknown_template_id_is_rejected(self):
        facts = process("/api/extract", {"documents": self.docs, "reviewed": True})["facts"]
        plan = process("/api/plan", {"facts": facts, "scene": "MDT"})
        with self.assertRaisesRegex(ValueError, "模板不可用"):
            process("/api/export", dict(documents=self.docs, facts=facts, plan=plan, approved=True, template="../file.pptx"))

    def test_local_hospital_templates(self):
        options = hospital_templates()
        if not options:
            self.skipTest("未配置院方模板包")
        facts = process("/api/extract", {"documents": self.docs, "reviewed": True})["facts"]
        plan = process("/api/plan", {"facts": facts, "scene": "MDT"})
        for key, (source_path, _, _, _) in options.items():
            with self.subTest(template=key):
                body = Presentation(source_path)
                output = process("/api/export", dict(documents=self.docs, facts=facts, plan=plan, approved=True, template=key))
                deck = Presentation(BytesIO(output))
                self.assertEqual((deck.slide_width, deck.slide_height), (body.slide_width, body.slide_height))
                cover = deck.slides[0]
                cover_text = cover._element.xpath(".//a:t/text()")
                self.assertIn(COVER_TITLES["MDT"], cover_text)
                self.assertNotIn("点击添加相关标题文字", cover_text)
                first_body = deck.slides[1]
                title = next(sh for sh in first_body.placeholders if sh.text == plan["slides"][0]["title"])
                self.assertGreater(title.left, 0)
                self.assertGreater(title.top, 0)
                self.assertTrue(any(sh.has_chart for slide in deck.slides for sh in slide.shapes))
                self.assertTrue(any(sh.has_table for slide in deck.slides for sh in slide.shapes))
