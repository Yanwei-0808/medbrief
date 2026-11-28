import unittest

from pptx import Presentation

from renderers.body_layout import BodyLayout, Evidence


class BodyLayoutTest(unittest.TestCase):
    def test_long_quote_survives_continuation_pages(self):
        for width in (8.6, 11.5):
            for method in ("evidence", "table"):
                with self.subTest(width=width, method=method):
                    deck = Presentation()
                    body = BodyLayout((0.5, 1.4, width, 4.8), 1, "205493", "495C70", "EEF3F9")
                    quote = "复查血红蛋白为88 g/L，请核对记录。" * 100
                    row = Evidence("住院第2天", quote, "资料1 · 行2")
                    def page(title):
                        return deck.slides.add_slide(deck.slide_layouts[6])
                    getattr(body, method)(page, "检验结果", [row])
                    self.assertGreater(len(deck.slides), 1)
                    contents = []
                    for slide in deck.slides:
                        if method == "table":
                            table = slide.shapes[0].table
                            contents.extend(r.cells[1].text for r in list(table.rows)[1:])
                        else:
                            contents.extend(sh.text for sh in slide.shapes
                                            if sh.has_text_frame and sh.text not in (row.label, row.source))
                    self.assertEqual("".join("".join(contents).split()), "".join(quote.split()))
