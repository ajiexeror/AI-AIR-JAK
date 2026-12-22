#!/usr/bin/env python3
"""
Convert `docs/API_TESTING_GUIDE.md` into a professionally styled Microsoft Word (.docx):
`docs/API_TESTING_GUIDE.docx`.

Pure Python standard library (zero external dependencies).
"""

from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape
import zipfile

BASE = Path(__file__).resolve().parent.parent
SRC_MD = BASE / "docs" / "API_TESTING_GUIDE.md"
OUT_DOCX = BASE / "docs" / "API_TESTING_GUIDE.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
BRAND_DARK = "163D47"
BRAND_ACCENT = "1D7A74"
TEXT_DARK = "1E293B"
TEXT_MUTED = "475569"
BG_SOFT = "F4F7F9"
BG_CALLOUT = "E6F4F1"
BORDER_LIGHT = "CBD5E1"


def _strip_md(text: str) -> str:
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    return text.strip()


def _inline_runs(text: str, size: int = 20, default_color: str = TEXT_DARK) -> str:
    """Render **bold** and `code` spans cleanly into OOXML runs."""
    tokens = re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text)
    runs = []
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            val = tok[2:-2]
            runs.append(
                f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
                f'<w:b/><w:color w:val="{default_color}"/><w:sz w:val="{size}"/></w:rPr>'
                f'<w:t xml:space="preserve">{escape(val)}</w:t></w:r>'
            )
        elif tok.startswith("`") and tok.endswith("`"):
            val = tok[1:-1]
            runs.append(
                f'<w:r><w:rPr><w:rFonts w:ascii="Courier New" w:hAnsi="Courier New"/>'
                f'<w:color w:val="{BRAND_DARK}"/><w:sz w:val="{max(17, size - 2)}"/>'
                f'<w:shd w:val="clear" w:color="auto" w:fill="EEF2F6"/></w:rPr>'
                f'<w:t xml:space="preserve">{escape(val)}</w:t></w:r>'
            )
        else:
            clean = re.sub(r"\*([^*]+)\*", r"\1", tok)
            runs.append(
                f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
                f'<w:color w:val="{default_color}"/><w:sz w:val="{size}"/></w:rPr>'
                f'<w:t xml:space="preserve">{escape(clean)}</w:t></w:r>'
            )
    return "".join(runs)


def _banner() -> str:
    return (
        f'<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/>'
        f'<w:tblBorders><w:top w:val="none"/><w:bottom w:val="none"/><w:left w:val="none"/>'
        f'<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/></w:tblBorders></w:tblPr>'
        f'<w:tblGrid><w:gridCol w:w="9360"/></w:tblGrid>'
        f'<w:tr><w:tc><w:tcPr><w:tcW w:w="9360" w:type="dxa"/>'
        f'<w:shd w:val="clear" w:color="auto" w:fill="{BRAND_DARK}"/>'
        f'<w:tcMar><w:top w:w="220" w:type="dxa"/><w:bottom w:w="220" w:type="dxa"/>'
        f'<w:left w:w="260" w:type="dxa"/><w:right w:w="260" w:type="dxa"/></w:tcMar></w:tcPr>'
        f'<w:p><w:pPr><w:spacing w:before="0" w:after="60"/></w:pPr>'
        f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:b/><w:color w:val="A7F3D0"/><w:sz w:val="20"/></w:rPr>'
        f'<w:t>PANDUAN PENGUJIAN API — SWAGGER UI &amp; CLI</w:t></w:r></w:p>'
        f'<w:p><w:pPr><w:spacing w:before="0" w:after="50"/></w:pPr>'
        f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:b/><w:color w:val="FFFFFF"/><w:sz w:val="36"/></w:rPr>'
        f'<w:t>AI AIR-JAK REST API Gateway</w:t></w:r></w:p>'
        f'<w:p><w:pPr><w:spacing w:before="0" w:after="0"/></w:pPr>'
        f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:color w:val="E2E8F0"/><w:sz w:val="19"/></w:rPr>'
        f'<w:t>Dokumentasi Uji 12 Endpoint FastAPI (:8000), ETL 4 Sumber, Autentikasi X-API-Key &amp; Verifikasi PostgreSQL</w:t></w:r></w:p>'
        f'</w:tc></w:tr></w:tbl>'
        f'<w:p><w:pPr><w:spacing w:before="0" w:after="100"/></w:pPr></w:p>'
    )


def _heading(text: str, level: int) -> str:
    size = 28 if level == 2 else 22
    color = BRAND_DARK if level == 2 else BRAND_ACCENT
    before = 240 if level == 2 else 150
    border = (
        f'<w:pBdr><w:bottom w:val="single" w:sz="8" w:space="4" w:color="{BRAND_ACCENT}"/></w:pBdr>'
        if level == 2
        else ""
    )
    return (
        f'<w:p><w:pPr><w:spacing w:before="{before}" w:after="80"/>{border}</w:pPr>'
        f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
        f'<w:b/><w:color w:val="{color}"/><w:sz w:val="{size}"/></w:rPr>'
        f'<w:t xml:space="preserve">{escape(_strip_md(text))}</w:t></w:r></w:p>'
    )


def _paragraph(text: str) -> str:
    return (
        f'<w:p><w:pPr><w:spacing w:before="30" w:after="90" w:line="264" w:lineRule="auto"/></w:pPr>'
        f'{_inline_runs(text)}</w:p>'
    )


def _list_item(marker: str, text: str) -> str:
    return (
        f'<w:p><w:pPr><w:ind w:left="360" w:hanging="180"/>'
        f'<w:spacing w:before="25" w:after="55" w:line="252" w:lineRule="auto"/></w:pPr>'
        f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
        f'<w:b/><w:color w:val="{BRAND_ACCENT}"/><w:sz w:val="20"/></w:rPr>'
        f'<w:t xml:space="preserve">{escape(marker)} </w:t></w:r>'
        f'{_inline_runs(text)}</w:p>'
    )


def _code_block(lines: list[str]) -> str:
    runs = []
    for i, ln in enumerate(lines):
        br = "<w:br/>" if i < len(lines) - 1 else ""
        runs.append(
            f'<w:r><w:rPr><w:rFonts w:ascii="Courier New" w:hAnsi="Courier New"/>'
            f'<w:color w:val="{TEXT_DARK}"/><w:sz w:val="17"/></w:rPr>'
            f'<w:t xml:space="preserve">{escape(ln)}</w:t>{br}</w:r>'
        )
    return (
        f'<w:p><w:pPr><w:spacing w:before="70" w:after="110" w:line="230" w:lineRule="auto"/>'
        f'<w:ind w:left="140" w:right="140"/>'
        f'<w:pBdr>'
        f'<w:top w:val="single" w:sz="4" w:space="6" w:color="{BORDER_LIGHT}"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="6" w:color="{BORDER_LIGHT}"/>'
        f'<w:left w:val="single" w:sz="16" w:space="8" w:color="{BRAND_ACCENT}"/>'
        f'<w:right w:val="single" w:sz="4" w:space="6" w:color="{BORDER_LIGHT}"/>'
        f'</w:pBdr>'
        f'<w:shd w:val="clear" w:color="auto" w:fill="{BG_SOFT}"/>'
        f'</w:pPr>{"".join(runs)}</w:p>'
    )


def _table(headers: list[str], rows: list[list[str]]) -> str:
    n = len(headers)
    if n == 5:
        widths = [920, 960, 2350, 1280, 3850] if "Route" in headers[2] else [920, 2100, 1300, 3940, 1100]
    else:
        w_each = 9360 // max(n, 1)
        widths = [w_each] * n
        widths[-1] += 9360 - sum(widths)

    grid_cols = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)

    def _cell(txt: str, width: int, fill: str, bold: bool = False, color: str = TEXT_DARK) -> str:
        b = "<w:b/>" if bold else ""
        return (
            f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>'
            f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>'
            f'<w:tcMar><w:top w:w="75" w:type="dxa"/><w:bottom w:w="75" w:type="dxa"/>'
            f'<w:left w:w="100" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tcMar></w:tcPr>'
            f'<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="228" w:lineRule="auto"/></w:pPr>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
            f'{b}<w:color w:val="{color}"/><w:sz w:val="18"/></w:rPr>'
            f'<w:t xml:space="preserve">{escape(_strip_md(txt))}</w:t></w:r></w:p></w:tc>'
        )

    hdr_row = (
        "<w:tr><w:trPr><w:tblHeader/></w:trPr>"
        + "".join(_cell(h, w, BRAND_DARK, bold=True, color="FFFFFF") for h, w in zip(headers, widths))
        + "</w:tr>"
    )
    body_rows = []
    for r_idx, row in enumerate(rows):
        bg = BG_SOFT if r_idx % 2 == 1 else "FFFFFF"
        padded = row + [""] * (n - len(row))
        body_rows.append(
            "<w:tr>"
            + "".join(_cell(v, w, bg, bold=(c_idx == 0)) for c_idx, (v, w) in enumerate(zip(padded[:n], widths)))
            + "</w:tr>"
        )

    borders = (
        f'<w:tblBorders>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{BRAND_DARK}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{BRAND_DARK}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{BORDER_LIGHT}"/>'
        f'<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    return (
        f'<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/>{borders}</w:tblPr>'
        f'<w:tblGrid>{grid_cols}</w:tblGrid>{hdr_row}{"".join(body_rows)}</w:tbl>'
        f'<w:p><w:pPr><w:spacing w:before="0" w:after="90"/></w:pPr></w:p>'
    )


def convert_markdown_to_body_xml(md_text: str) -> str:
    lines = md_text.splitlines()
    parts = [_banner()]
    i = 0
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()

        if not stripped or stripped == "---" or stripped.startswith("# "):
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # skip closing ```
            parts.append(_code_block(code_lines))
            continue

        # Markdown table
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s\-:|]+\|$", lines[i + 1].strip()):
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            parts.append(_table(headers, rows))
            continue

        # Headings
        if stripped.startswith("## "):
            parts.append(_heading(stripped[3:], 2))
            i += 1
            continue
        if stripped.startswith("### "):
            parts.append(_heading(stripped[4:], 3))
            i += 1
            continue

        # Bullet or numbered list
        m_num = re.match(r"^(\d+\.)\s+(.*)$", stripped)
        if m_num:
            parts.append(_list_item(m_num.group(1), m_num.group(2)))
            i += 1
            continue
        if stripped.startswith("- "):
            parts.append(_list_item("•", stripped[2:]))
            i += 1
            continue

        parts.append(_paragraph(stripped))
        i += 1

    sect_pr = (
        '<w:sectPr>'
        '<w:headerReference w:type="default" r:id="rId1"/>'
        '<w:footerReference w:type="default" r:id="rId2"/>'
        '<w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1000" w:right="1200" w:bottom="1000" w:left="1200" w:header="500" w:footer="500" w:gutter="0"/>'
        '</w:sectPr>'
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<w:body>{"".join(parts)}{sect_pr}</w:body></w:document>'
    )


def generate_docx() -> Path:
    md_text = SRC_MD.read_text(encoding="utf-8")
    doc_xml = convert_markdown_to_body_xml(md_text)

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>'
        '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>'
        "</Relationships>"
    )
    header_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:hdr xmlns:w="{W_NS}">'
        '<w:p><w:pPr><w:jc w:val="right"/></w:pPr>'
        f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:color w:val="{TEXT_MUTED}"/><w:sz w:val="16"/></w:rPr>'
        "<w:t>AI AIR-JAK • Panduan Pengujian API (Swagger UI &amp; CLI)</w:t></w:r></w:p></w:hdr>"
    )
    footer_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:ftr xmlns:w="{W_NS}">'
        '<w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
        f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:color w:val="{TEXT_MUTED}"/><w:sz w:val="16"/></w:rPr>'
        '<w:t xml:space="preserve">AI AIR-JAK API Testing Guide   |   Halaman </w:t></w:r>'
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        '<w:r><w:t>1</w:t></w:r>'
        '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        "</w:p></w:ftr>"
    )

    with zipfile.ZipFile(OUT_DOCX, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("word/header1.xml", header_xml)
        zf.writestr("word/footer1.xml", footer_xml)

    print(f"Generated: {OUT_DOCX} ({OUT_DOCX.stat().st_size} bytes)")
    return OUT_DOCX


if __name__ == "__main__":
    generate_docx()
