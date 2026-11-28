"""Fit clinical evidence into the body rectangle supplied by the PowerPoint layout.

Geometry and type sizes are in points. Explicit line breaks keep wrapping,
pagination and editable PowerPoint text in agreement.
"""
from dataclasses import dataclass
from functools import lru_cache
import re
import unicodedata

from PIL import ImageFont
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt


@lru_cache(maxsize=1)
def _font():
    for filename in ("msyh.ttc", "NotoSansCJK-Regular.ttc"):
        try:
            return ImageFont.truetype(filename, 100)
        except OSError:
            pass
    return None


@lru_cache(maxsize=4096)
def _advance(char):
    font = _font()
    if font:
        return font.getlength(char) / 100
    return 1 if unicodedata.east_asian_width(char) in ("F", "W") else .68


def wrap(text, width, size):
    limit = width / size * .96
    lines = []
    for paragraph in text.replace("\v", "\n").split("\n"):
        line, used = "", 0
        for token in re.findall(r"[A-Za-z0-9]+(?:[./:%-][A-Za-z0-9]+)*|.", paragraph):
            advance = sum(_advance(char) for char in token)
            parts = token if advance > limit else (token,)
            for part in parts:
                length = advance if part == token else _advance(part)
                if line and used + length > limit:
                    lines.append(line.rstrip())
                    line, used = "", 0
                if line or not part.isspace():
                    line += part
                    used += length
        lines.append(line.rstrip())
    return lines


def batches(items, available, gap):
    batch, used = [], 0
    for item in items:
        if batch and used + gap + item.height > available:
            yield batch
            batch, used = [], 0
        used += item.height + (gap if batch else 0)
        batch.append(item)
    if batch:
        yield batch


@dataclass
class Evidence:
    label: str
    text: str
    source: str = ""
    highlight: bool = False


@dataclass
class Row:
    columns: list
    height: float
    highlight: bool = False


class BodyLayout:
    def __init__(self, area, scale, accent, muted, stripe):
        self.x, self.y, self.w, self.h = (inches * 72 for inches in area)
        self.scale = scale
        self.accent, self.muted, self.stripe = accent, muted, stripe

    def text(self, slide, x, y, w, h, lines, size, color, bold=False):
        box = slide.shapes.add_textbox(Pt(x), Pt(y), Pt(w), Pt(h))
        frame = box.text_frame
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        frame.auto_size = MSO_AUTO_SIZE.NONE
        frame.word_wrap = False
        p = frame.paragraphs[0]
        p.text = "\v".join(lines)
        set_font(p)
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = RGBColor.from_string(color)
        p.line_spacing = Pt(size * 1.32)
        return box

    def rule(self, slide, x, y, width, height, color):
        shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(x), Pt(y), Pt(width), Pt(height))
        shape.fill.solid()
        shape.fill.fore_color.rgb = RGBColor.from_string(color)
        shape.line.fill.background()

    def evidence(self, page, title, records, timeline=False):
        if not records:
            page(title)
            return
        k = self.scale
        # A single finding is the focal point. Multiple facts share a label
        # column, with their source immediately below each quote.
        gutter = self.w * .205 if len(records) > 1 and any(r.label for r in records) else 0
        inset = self.w * .025
        width = self.w - gutter - 2 * inset
        max_size = 42 if len(records) == 1 else 36 if len(records) <= 3 else 30
        label_size, source_size = 19 * k, 14 * k
        gap = 12 * k
        for points in range(max_size, 23, -2):
            size = points * k
            rows = []
            for r in records:
                label = wrap(r.label, gutter - inset if gutter else width, label_size) if r.label else []
                lines = wrap(r.text, width, size)
                label_h = len(label) * label_size * 1.32
                source = wrap(r.source,width,source_size) if r.source else []
                source_h = len(source) * source_size * 1.32 + 5*k if source else 0
                prefix_h = label_h + 5*k if label and not gutter else 0
                capacity = max(1, int((self.h - prefix_h - source_h - 4*k) / (size * 1.32)))
                for start in range(0, len(lines), capacity):
                    chunk = lines[start:start+capacity]
                    h = max(label_h, prefix_h + len(chunk)*size*1.32 + source_h) + 4*k
                    rows.append(Row([label, chunk, source], h, r.highlight))
            if sum(row.height for row in rows) + gap*(len(rows)-1) <= self.h:
                break
        for number, batch in enumerate(batches(rows, self.h, gap)):
            slide = page(title + ("（续）" if number else ""))
            free = max(0, self.h - sum(row.height for row in batch))
            spacing = min(40*k, free / max(1, len(batch)-.35))
            y = self.y + (free - spacing*(len(batch)-1)) * .43
            for i, row in enumerate(batch):
                label, lines, source = row.columns
                if i:
                    self.rule(slide, self.x+inset, y-spacing/2, self.w-2*inset, .7*k, "CCD8DF")
                x = self.x + inset
                if label:
                    self.text(slide, x, y, gutter-inset if gutter else width, len(label)*label_size*1.32,
                              label, label_size, self.accent, True)
                text_y = y + (len(label)*label_size*1.32 + 5*k if label and not gutter else 0)
                if timeline:
                    self.rule(slide, self.x, y+3*k, 3*k, min(26*k,row.height-3*k), self.accent)
                quote_h = len(lines)*size*1.32
                self.text(slide, x+gutter, text_y, width, quote_h, lines, size,
                          "A03138" if row.highlight else "223643", len(records)==1)
                if source:
                    self.text(slide, x+gutter, text_y+quote_h+5*k, width, len(source)*source_size*1.32,
                              source, source_size, self.muted)
                y += row.height + spacing

    def table(self, page, title, records):
        k = self.scale
        widths = [self.w*fraction for fraction in (.20, .60, .20)]
        header_h, pad = 40*k, 9*k
        available = self.h-header_h
        for points in range(30 if len(records)<=3 else 26, 19, -2):
            sizes = [points*k*.80, points*k, points*k*.72]
            rows = []
            for record in records:
                cols = [wrap(value, width-2*pad, size)
                        for value, width, size in zip((record.label,record.text,record.source),widths,sizes)]
                capacity = max(1, int((available-2*pad)/(sizes[1]*1.32)))
                for start in range(0, len(cols[1]), capacity):
                    cells = [cols[0], cols[1][start:start+capacity], cols[2]]
                    h = max(len(lines)*size*1.32 for lines,size in zip(cells,sizes)) + 2*pad
                    rows.append(Row(cells,h,highlight=record.highlight))
            if sum(row.height for row in rows) <= available:
                break
        for number, batch in enumerate(batches(rows, available, 0)):
            slide = page(title + ("（续）" if number else ""))
            needed = sum(row.height for row in batch)
            extra = min((available-needed)/len(batch), 58*k)
            total = header_h + needed + extra*len(batch)
            y = self.y + (self.h-total)*.44
            table = slide.shapes.add_table(len(batch)+1,3,Pt(self.x),Pt(y),Pt(self.w),Pt(total)).table
            for col,width in zip(table.columns,widths):
                col.width = Pt(width)
            header = Row([["时间"],["结果摘要"],["来源"]],header_h)
            for i,row in enumerate([header,*batch]):
                table.rows[i].height = Pt(row.height + (extra if i else 0))
                for j,lines in enumerate(row.columns):
                    cell = table.cell(i,j)
                    cell.margin_left = cell.margin_right = Pt(pad)
                    cell.margin_top = cell.margin_bottom = 0
                    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                    cell.text_frame.word_wrap = False
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = RGBColor.from_string(self.accent if not i else self.stripe if i%2 else "FFFFFF")
                    p = cell.text_frame.paragraphs[0]
                    p.text = "\v".join(lines)
                    size = sizes[j] if i else 20*k
                    p.font.size = Pt(size)
                    set_font(p)
                    p.line_spacing = Pt(size*1.32)
                    p.font.bold = i==0
                    p.font.color.rgb = RGBColor.from_string("FFFFFF" if not i else "A03138" if row.highlight and j==1 else "223643")


def set_font(paragraph):
    font = paragraph.font
    font.name = "Microsoft YaHei"
    # PPTX stores CJK and Latin typefaces separately. Use the face measured above.
    east_asian = OxmlElement("a:ea")
    east_asian.set("typeface", "Microsoft YaHei")
    font._rPr.append(east_asian)
