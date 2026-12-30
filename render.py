import re
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED

from docx import Document
from lxml import etree as xml
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

AUTO = ("doc.number", "doc.date")
TOKEN = re.compile(r"{{\s*([a-zA-Z][a-zA-Z0-9._]{0,59})\s*}}")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
FONTS = Path("/usr/share/fonts/truetype/dejavu")
for name, file in (("Book", "DejaVuSans.ttf"), ("Strong", "DejaVuSans-Bold.ttf")):
    pdfmetrics.registerFont(TTFont(name, str(FONTS / file)))


def variables(text):
    stripped = TOKEN.sub("", text)
    if "{{" in stripped or "}}" in stripped or not text.strip():
        raise ValueError("Invalid variable")
    keys = list(dict.fromkeys(TOKEN.findall(text)))
    if len(keys) > 40 or len(text) > 30000 or len(TOKEN.findall(text)) > 250:
        raise ValueError("Template too large")
    return keys


def replace(nodes, text, values):
    # Reverse edits preserve the offsets of earlier placeholders split across runs.
    offsets = [(i, n) for i, node in enumerate(nodes) for n in range(len(node.text or ""))]
    for m in reversed(list(TOKEN.finditer(text))):
        first, start = offsets[m.start()]
        last, end = offsets[m.end()-1]
        suffix = nodes[last].text[end+1:]
        nodes[first].text = nodes[first].text[:start] + values[m[1]] + (suffix if first == last else "")
        if first != last:
            for i in range(first+1, last):
                nodes[i].text = ""
            nodes[last].text = suffix
        for i in (first, last):
            nodes[i].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")


def package(raw, values=None):
    out = BytesIO()
    lines = []
    with ZipFile(BytesIO(raw)) as archive, ZipFile(out, "w", ZIP_DEFLATED) as result:
        parts = archive.infolist()
        if len(parts) > 400 or sum(p.file_size for p in parts) > 24*1024**2:
            raise ValueError("Package too large")
        names = {p.filename.lower() for p in parts}
        if len(names) != len(parts) or not {"word/document.xml", "[content_types].xml", "_rels/.rels"} <= names:
            raise ValueError("Invalid package")
        for part in parts:
            path = part.filename.lower()
            if any(name in path for name in ("../", "vbaproject", "activex/", "embeddings/", "afchunk", "\\")):
                raise ValueError("Unsupported part")
            data = archive.read(part)
            if path.endswith((".rels", ".xml")):
                root = xml.fromstring(data, xml.XMLParser(resolve_entities=False, no_network=True, load_dtd=False))
                if root.getroottree().docinfo.doctype:
                    raise ValueError("DOCTYPE")
                if path.endswith(".rels") and any(node.get("TargetMode") == "External" for node in root):
                    raise ValueError("External relationship")
                if re.fullmatch(r"word/(document|header\d*|footer\d*)\.xml", path):
                    if any(next(root.iter(W + name), None) is not None
                           for name in ("instrText", "fldSimple", "txbxContent", "altChunk", "del", "ins")):
                        raise ValueError("Unsupported field")
                    for para in root.iter(W+"p"):
                        nodes = list(para.iter(W+"t"))
                        text = "".join(node.text or "" for node in nodes)
                        if text.strip():
                            variables(text)
                        lines.append(text)
                        if values is not None:
                            replace(nodes, text, values)
                    data = xml.tostring(root, encoding="UTF-8", xml_declaration=True, standalone=True)
            if values is not None:
                result.writestr(part.filename, data)
    if values is not None:
        return out.getvalue()
    text = "\n".join(lines)
    variables(text)
    return text


def word(raw, filled, values):
    if raw:
        return package(raw, values)
    doc = Document()
    for i, line in enumerate(filled.splitlines()):
        if i == 0:
            doc.add_heading(line, level=1)
        else:
            doc.add_paragraph(line)
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def pdf(filled, number, date, images=None):
    result = BytesIO()
    doc = SimpleDocTemplate(result, pagesize=A4, topMargin=88, bottomMargin=70,
                            leftMargin=52, rightMargin=52, title=number, author="Bazaltix Docs")

    def frame(c, _):
        c.setFillColor(colors.HexColor("#dd5809"))
        c.rect(54, 788, 26, 4, fill=1, stroke=0)
        c.setFont("Strong", 10)
        c.drawString(90, 786, "№ " + number)
        c.setFillColor(colors.HexColor("#475569"))
        c.setFont("Book", 10)
        c.drawRightString(540, 786, date)
        c.drawRightString(540, 38, f"{number}   /   {c.getPageNumber()}")

    heading = ParagraphStyle("heading", fontName="Strong", fontSize=19, leading=25, spaceAfter=18)
    body = ParagraphStyle("body", fontName="Book", fontSize=11, leading=17, spaceAfter=5)
    flow = [Paragraph(escape(line), heading if not i else body) if line.strip() else Spacer(1, 10)
            for i, line in enumerate(filled.splitlines())]
    from reportlab.platypus import Image
    for key, data in (images or {}).items():
        pic = Image(BytesIO(data),width=116,height=64,kind="proportional",hAlign="LEFT")
        if key=="logo":
            flow[:0] = [pic, Spacer(1,12)]
        else:
            flow.extend([Spacer(1,10),pic])
    doc.build(flow, onFirstPage=frame, onLaterPages=frame)
    return result.getvalue()


def artwork(encoded):
    """Normalize user images before inserting them into either format."""
    import base64
    from PIL import Image, ImageOps

    result = {}
    for key, value in encoded.items():
        raw = base64.b64decode(value, validate=True)
        if len(raw)>768*1024:
            raise ValueError()
        with Image.open(BytesIO(raw), formats=["PNG","JPEG"]) as image:
            if image.width*image.height>8000000:
                raise ValueError()
            image = ImageOps.exif_transpose(image).convert("RGBA")
            image.thumbnail((600,300))
            buf = BytesIO()
            image.save(buf,format="PNG")
            result[key] = buf.getvalue()
    return result


def decorate(raw, images):
    from docx.shared import Mm
    doc = Document(BytesIO(raw))
    for key, data in images.items():
        p = doc.add_paragraph()
        if key == "logo":
            body = doc._element.body
            body.insert(0,p._p)
        else:
            p.add_run("Подпись   " if key=="signature" else "Печать   ")
        shape = p.add_run().add_picture(BytesIO(data),width=Mm(40))
        if shape.height>Mm(23):
            shape.width = int(shape.width*Mm(23)/shape.height)
            shape.height = Mm(23)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()
