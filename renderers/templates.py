"""Load the hospital's local PPTX assets and keep their editable PowerPoint layouts."""
import os
from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.opc.constants import RELATIONSHIP_TARGET_MODE as TM
from pptx.opc.package import Part, _Relationship
from pptx.opc.packuri import PackURI
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement


HOSPITAL = "中山大学附属第五医院"
ROOT = Path(__file__).resolve().parents[1]
BODY_SLIDES = {"1": 3, "2": 2, "3": 3}
BUILTIN = "ppt-master"
CUSTOM = "custom"
COVER_TITLES = {
    "MDT": "多学科会诊汇报",
    "教学病例": "教学病例分析",
    "疑难病例": "科室疑难病例讨论",
}


def hospital_templates():
    configured = os.getenv("MEDBRIEF_HOSPITAL_TEMPLATE_DIR")
    roots = [Path(configured)] if configured else sorted(ROOT.parent.glob(f"{HOSPITAL}PPT参考模版*"))
    files = {}
    for root in roots:
        for path in sorted(root.rglob(f"{HOSPITAL}PPT模版*.pptx")):
            files.setdefault(path.name, path)
    choices = {}
    for ratio in ("16:9", "4:3"):
        suffix = f"（尺寸比例{ratio.replace(':', '：')}）.pptx"
        for variant in (*BODY_SLIDES, "meeting"):
            stem = "—会议封面" if variant == "meeting" else variant
            body_variant = "2" if variant == "meeting" else variant
            body = files.get(f"{HOSPITAL}PPT模版{body_variant}{suffix}")
            cover = files.get(f"{HOSPITAL}PPT模版{stem}{suffix}")
            if body and cover:
                key = f"hospital-{ratio.replace(':', 'x')}-{variant}"
                name = "会议封面 + 模板 2 正文" if variant == "meeting" else f"模板 {variant}"
                choices[key] = (body, cover, variant, f"中山五院 · {ratio} · {name}")
    return choices


def template_catalog():
    options = [{"id": key, "label": data[3]} for key, data in hospital_templates().items()]
    options.append({"id": BUILTIN, "label": "PPT Master · 通用 16:9"})
    if os.getenv("MEDBRIEF_PPTX_TEMPLATE"):
        options.insert(0, {"id": CUSTOM, "label": "服务器配置的模板"})
    return {"options": options, "default": options[0]["id"]}


def remove_example_slides(deck, keep_cover=False):
    slides = deck.slides._sldIdLst
    for slide_id in list(slides)[int(keep_cover):]:
        deck.part.drop_rel(slide_id.rId)
        slides.remove(slide_id)
    # Source section lists refer to slide IDs that have now been removed.
    for section_list in deck._element.xpath(".//*[local-name()='sectionLst']"):
        extension = section_list.getparent()
        extension.getparent().remove(extension)


def fill_cover(slide, title):
    for shape in list(slide.shapes):
        if not shape.has_text_frame:
            children = getattr(shape, "shapes", ())
            for child in children:
                if getattr(child, "text", "") == "您的内容请写在这里":
                    replace_cover_text(child, title)
                elif "XXXX" in getattr(child, "text", ""):
                    shape._element.getparent().remove(shape._element)
                    break
            continue
        if "点击添加相关标题文字" in shape.text:
            replace_cover_text(shape, title)
            for paragraph in shape.text_frame.paragraphs:
                if "XX" in paragraph.text:
                    paragraph.clear()
        elif "XXXX" in shape.text or (shape.is_placeholder and not shape.text):
            shape._element.getparent().remove(shape._element)
    for rel in list(slide.part.rels.values()):
        if rel.reltype == RT.NOTES_SLIDE:
            slide.part.drop_rel(rel.rId)


def replace_cover_text(shape, title):
    for paragraph in shape.text_frame.paragraphs:
        if paragraph.text.strip() in ("点击添加相关标题文字", "您的内容请写在这里"):
            first, *rest = paragraph.runs
            first.text = title
            for run in rest:
                run.text = ""


def prepend_meeting_cover(deck, meeting, title):
    """Copy the slide, layout, theme and artwork with their original relationship IDs."""
    if (deck.slide_width, deck.slide_height) != (meeting.slide_width, meeting.slide_height):
        raise ValueError("会议封面与正文模板的幻灯片尺寸必须一致")
    slide = meeting.slides[0]
    fill_cover(slide, title)
    master = slide.slide_layout.slide_master
    imported = {}
    package = deck.part.package

    def copy(source):
        if source in imported:
            return imported[source]
        uri = PackURI(f"{source.partname.baseURI}/meeting_{source.partname.filename}")
        target = imported[source] = Part(uri, source.content_type, package, source.blob)
        for rel in source.rels.values():
            destination = rel.target_ref if rel.is_external else copy(rel.target_part)
            target.rels._rels[rel.rId] = _Relationship(
                uri.baseURI, rel.rId, rel.reltype, TM.EXTERNAL if rel.is_external else TM.INTERNAL, destination
            )
        return target

    # Use unique master and layout IDs in the combined presentation.
    master_list = deck._element.sldMasterIdLst
    ids = master_list.xpath("./p:sldMasterId/@id")
    for existing in deck.slide_masters:
        ids += existing._element.xpath("./p:sldLayoutIdLst/p:sldLayoutId/@id")
    master_id = max(map(int, ids), default=2147483647) + 1
    for offset, layout_id in enumerate(master._element.xpath("./p:sldLayoutIdLst/p:sldLayoutId"), 1):
        layout_id.set("id", str(master_id + offset))
    entry = OxmlElement("p:sldMasterId")
    entry.set("id", str(master_id))
    entry.set(qn("r:id"), deck.part.relate_to(copy(master.part), RT.SLIDE_MASTER))
    master_list.append(entry)
    slides = deck.slides._sldIdLst
    cover_id = slides.add_sldId(deck.part.relate_to(copy(slide.part), RT.SLIDE))
    slides.insert(0, cover_id)


class HospitalDeck:
    def __init__(self, option, title):
        body_path, cover_path, variant, _ = option
        self.deck = Presentation(body_path)
        example = self.deck.slides[BODY_SLIDES["2" if variant == "meeting" else variant]]
        self.layout = example.slide_layout
        self.body_idx = next(
            p.placeholder_format.idx for p in example.placeholders
            if p.placeholder_format.type == PP_PLACEHOLDER.OBJECT
        )
        self.title_idx = next(
            p.placeholder_format.idx for p in example.placeholders
            if p.placeholder_format.idx != self.body_idx
        )
        title_slot = example.placeholders[self.title_idx]
        self.title_bounds = (title_slot.left, title_slot.top,
                             min(title_slot.width, self.deck.slide_width - title_slot.left), title_slot.height)
        body = example.placeholders[self.body_idx]
        left, top, width, height = (getattr(body, name).inches for name in ("left", "top", "width", "height"))
        self.area = (left, top, min(width, self.deck.slide_width.inches - left),
                     min(height, self.deck.slide_height.inches - top))
        keep_cover = body_path == cover_path
        if keep_cover:
            fill_cover(self.deck.slides[0], title)
        remove_example_slides(self.deck, keep_cover)
        self.meeting_path = None if keep_cover else cover_path
        self.title = title

    def page(self, title):
        slide = self.deck.slides.add_slide(self.layout)
        title_slot = slide.placeholders[self.title_idx]
        title_slot.text = title
        title_slot.left, title_slot.top, title_slot.width, title_slot.height = self.title_bounds
        body_slot = slide.placeholders[self.body_idx]
        body_slot._element.getparent().remove(body_slot._element)
        return slide

    def finish(self):
        if self.meeting_path:
            prepend_meeting_cover(self.deck, Presentation(self.meeting_path), self.title)
