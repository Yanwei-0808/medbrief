"""Native PowerPoint adapter for bundled PPT Master Presentation Core layouts."""
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree

from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt


ASSETS = Path(__file__).with_name("ppt_master_assets")
STYLES = {"MDT": "consulting-decision", "教学病例": "workshop-teaching", "疑难病例": "academic-research"}


@lru_cache(maxsize=3)
def design_guidance(scene):
    spec = (ASSETS / (STYLES[scene] + ".md")).read_text(encoding="utf8")
    fields = ("Argument Flow", "Page Message Discipline", "Claim Discipline")
    return {
        label: line.partition("**: ")[2]
        for line in spec.splitlines()
        for label in fields if line.startswith(f"- **{label}**: ")
    }


@lru_cache(maxsize=2)
def layout(cover):
    filename = "01_title_slide.svg" if cover else "06_title_only.svg"
    return ElementTree.parse(ASSETS / filename).getroot()


def draw_header(slide, title, subtitle=None):
    # The bundled layouts use a 1280 x 720 coordinate system at 96 dpi.
    def coord(value):
        return Inches(float(value) / 96)

    root = layout(subtitle is not None)
    for rect in root.findall("{*}rect"):
        if rect.get("data-pptx-layer") != "layout":
            continue
        mark = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, *(coord(rect.attrib[k]) for k in ("x","y","width","height")))
        mark.fill.solid()
        mark.fill.fore_color.rgb = RGBColor.from_string(rect.attrib["fill"][1:])
        mark.line.fill.background()
    for slot in root.findall("{*}g"):
        carrier = slot.find("{*}text")
        box = slide.shapes.add_textbox(*(coord(n) for n in slot.attrib["data-pptx-bounds"].split()))
        frame = box.text_frame
        frame.word_wrap = True
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        paragraph = frame.paragraphs[0]
        paragraph.text = title if slot.attrib["data-pptx-placeholder"] == "title" else subtitle
        paragraph.font.name = "Microsoft YaHei"
        paragraph.font.size = Pt(float(carrier.attrib["font-size"]) * .75)
        paragraph.font.bold = carrier.get("font-weight") == "700"
        paragraph.font.color.rgb = RGBColor.from_string(carrier.attrib["fill"][1:])
