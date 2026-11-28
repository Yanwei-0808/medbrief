import json
import os
import unittest
from io import BytesIO
from unittest.mock import patch

from server import ROOT, process
from providers.model import ModelError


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
        transport.side_effect = [response({"groups":{}}), response({"titles":["检验结果"]}), response({})]
        facts = process("/api/extract", dict(request, synthetic_demo=True))["facts"]
        params = dict(facts=facts, scene="MDT", synthetic_demo=True)
        plan = process("/api/plan", params)
        self.assertEqual(plan["slides"][1]["title"], "检验结果")
        for call in transport.call_args_list:
            sent = call.args[0]
            self.assertEqual(sent.full_url,"https://demo.invalid/v1/chat/completions")
            self.assertEqual(sent.get_header("Authorization"),"Bearer fixture")
            self.assertEqual(json.loads(sent.data)["model"], "demo")
        with self.assertRaises(ModelError):
            process("/api/plan", params)
