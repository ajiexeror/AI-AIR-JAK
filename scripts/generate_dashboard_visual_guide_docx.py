#!/usr/bin/env python3
"""
Generate a richly illustrated, easy-to-read Microsoft Word (.docx) user guide
for every menu of the AI AIR-JAK Dashboard, embedding live high-resolution
screenshots from `docs/screenshots/`.

Output: `docs/Panduan_Visual_Dashboard_AI_AIR_JAK.docx`
Pure Python standard library (zero external dependencies).
"""

from __future__ import annotations

import re
import struct
from pathlib import Path
from xml.sax.saxutils import escape
import zipfile

BASE = Path(__file__).resolve().parent.parent
SHOT_DIR = BASE / "docs" / "screenshots"
OUT_DOCX = BASE / "docs" / "Panduan_Visual_Dashboard_AI_AIR_JAK.docx"

# Brand palette matching AI AIR-JAK SaaS UI
BRAND_DARK = "163D47"
BRAND_ACCENT = "1D7A74"
BRAND_SOFT = "E6F4F1"
TEXT_DARK = "1E293B"
TEXT_MUTED = "475569"
BG_SOFT = "F4F7F9"
BG_WARN = "FEF3C7"
BORDER_WARN = "D97706"
BORDER_LIGHT = "CBD5E1"


def _png_dimensions(png_path: Path) -> tuple[int, int]:
    data = png_path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a valid PNG file: {png_path}")
    width, height = struct.unpack(">II", data[16:24])
    return int(width), int(height)


def _inline_runs(text: str, size: int = 20, default_color: str = TEXT_DARK) -> str:
    lines = text.split("\n")
    out_parts = []
    for l_idx, line in enumerate(lines):
        if l_idx > 0:
            out_parts.append("<w:r><w:br/></w:r>")
        tokens = re.split(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)", line)
        for tok in tokens:
            if not tok:
                continue
            if tok.startswith("**") and tok.endswith("**"):
                val = tok[2:-2]
                out_parts.append(
                    f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
                    f'<w:b/><w:color w:val="{default_color}"/><w:sz w:val="{size}"/></w:rPr>'
                    f'<w:t xml:space="preserve">{escape(val)}</w:t></w:r>'
                )
            elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
                val = tok[1:-1]
                out_parts.append(
                    f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
                    f'<w:i/><w:color w:val="{TEXT_MUTED}"/><w:sz w:val="{size}"/></w:rPr>'
                    f'<w:t xml:space="preserve">{escape(val)}</w:t></w:r>'
                )
            elif tok.startswith("`") and tok.endswith("`"):
                val = tok[1:-1]
                out_parts.append(
                    f'<w:r><w:rPr><w:rFonts w:ascii="Courier New" w:hAnsi="Courier New"/>'
                    f'<w:color w:val="{BRAND_DARK}"/><w:sz w:val="{max(17, size - 2)}"/>'
                    f'<w:shd w:val="clear" w:color="auto" w:fill="EEF2F6"/></w:rPr>'
                    f'<w:t xml:space="preserve">{escape(val)}</w:t></w:r>'
                )
            else:
                out_parts.append(
                    f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
                    f'<w:color w:val="{default_color}"/><w:sz w:val="{size}"/></w:rPr>'
                    f'<w:t xml:space="preserve">{escape(tok)}</w:t></w:r>'
                )
    return "".join(out_parts)


class DocxBuilder:
    def __init__(self) -> None:
        self.blocks: list[str] = []
        self.images: list[tuple[str, str, Path]] = []  # (rId, media_name, path)
        self._docpr_id = 1

    def page_break(self) -> None:
        self.blocks.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')

    def spacer(self, pts: int = 80) -> None:
        self.blocks.append(f'<w:p><w:pPr><w:spacing w:before="0" w:after="{pts}"/></w:pPr></w:p>')

    def cover_banner(self) -> None:
        self.blocks.append(
            f'<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/>'
            f'<w:tblBorders><w:top w:val="none"/><w:bottom w:val="none"/><w:left w:val="none"/>'
            f'<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/></w:tblBorders></w:tblPr>'
            f'<w:tblGrid><w:gridCol w:w="9360"/></w:tblGrid>'
            f'<w:tr><w:tc><w:tcPr><w:tcW w:w="9360" w:type="dxa"/>'
            f'<w:shd w:val="clear" w:color="auto" w:fill="{BRAND_DARK}"/>'
            f'<w:tcMar><w:top w:w="280" w:type="dxa"/><w:bottom w:w="280" w:type="dxa"/>'
            f'<w:left w:w="300" w:type="dxa"/><w:right w:w="300" w:type="dxa"/></w:tcMar></w:tcPr>'
            f'<w:p><w:pPr><w:spacing w:before="0" w:after="70"/></w:pPr>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:b/><w:color w:val="A7F3D0"/><w:sz w:val="21"/></w:rPr>'
            f'<w:t>PANDUAN VISUAL PENGGUNA &amp; CARA MEMBACA GRAFIK</w:t></w:r></w:p>'
            f'<w:p><w:pPr><w:spacing w:before="0" w:after="60"/></w:pPr>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:b/><w:color w:val="FFFFFF"/><w:sz w:val="40"/></w:rPr>'
            f'<w:t>Dashboard AI AIR-JAK</w:t></w:r></w:p>'
            f'<w:p><w:pPr><w:spacing w:before="0" w:after="0"/></w:pPr>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:color w:val="E2E8F0"/><w:sz w:val="20"/></w:rPr>'
            f'<w:t>Explainable Urban Air Quality Intelligence &amp; Decision Support Platform — DKI Jakarta</w:t></w:r></w:p>'
            f'</w:tc></w:tr></w:tbl>'
        )
        self.spacer(110)

    def h1(self, title: str, subtitle: str = "") -> None:
        self.blocks.append(
            f'<w:p><w:pPr><w:spacing w:before="180" w:after="60"/>'
            f'<w:pBdr><w:bottom w:val="single" w:sz="10" w:space="5" w:color="{BRAND_ACCENT}"/></w:pBdr></w:pPr>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
            f'<w:b/><w:color w:val="{BRAND_DARK}"/><w:sz w:val="29"/></w:rPr>'
            f'<w:t xml:space="preserve">{escape(title)}</w:t></w:r></w:p>'
        )
        if subtitle:
            self.blocks.append(
                f'<w:p><w:pPr><w:spacing w:before="20" w:after="90"/></w:pPr>'
                f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
                f'<w:i/><w:color w:val="{TEXT_MUTED}"/><w:sz w:val="19"/></w:rPr>'
                f'<w:t xml:space="preserve">{escape(subtitle)}</w:t></w:r></w:p>'
            )

    def h2(self, title: str) -> None:
        self.blocks.append(
            f'<w:p><w:pPr><w:spacing w:before="150" w:after="60"/><w:keepNext/></w:pPr>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
            f'<w:b/><w:color w:val="{BRAND_ACCENT}"/><w:sz w:val="23"/></w:rPr>'
            f'<w:t xml:space="preserve">{escape(title)}</w:t></w:r></w:p>'
        )

    def p(self, text: str) -> None:
        self.blocks.append(
            f'<w:p><w:pPr><w:spacing w:before="30" w:after="85" w:line="264" w:lineRule="auto"/></w:pPr>'
            f'{_inline_runs(text)}</w:p>'
        )

    def bullet(self, text: str) -> None:
        self.blocks.append(
            f'<w:p><w:pPr><w:ind w:left="360" w:hanging="180"/>'
            f'<w:spacing w:before="25" w:after="55" w:line="252" w:lineRule="auto"/></w:pPr>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
            f'<w:b/><w:color w:val="{BRAND_ACCENT}"/><w:sz w:val="20"/></w:rPr>'
            f'<w:t xml:space="preserve">•  </w:t></w:r>'
            f'{_inline_runs(text)}</w:p>'
        )

    def callout(self, title: str, text: str, warn: bool = False) -> None:
        bg = BG_WARN if warn else BRAND_SOFT
        border = BORDER_WARN if warn else BRAND_ACCENT
        title_col = "92400E" if warn else BRAND_DARK
        self.blocks.append(
            f'<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/>'
            f'<w:tblBorders><w:top w:val="none"/><w:bottom w:val="none"/><w:right w:val="none"/>'
            f'<w:insideH w:val="none"/><w:insideV w:val="none"/>'
            f'<w:left w:val="single" w:sz="24" w:space="0" w:color="{border}"/></w:tblBorders></w:tblPr>'
            f'<w:tblGrid><w:gridCol w:w="9360"/></w:tblGrid>'
            f'<w:tr><w:tc><w:tcPr><w:tcW w:w="9360" w:type="dxa"/>'
            f'<w:shd w:val="clear" w:color="auto" w:fill="{bg}"/>'
            f'<w:tcMar><w:top w:w="100" w:type="dxa"/><w:bottom w:w="100" w:type="dxa"/>'
            f'<w:left w:w="180" w:type="dxa"/><w:right w:w="160" w:type="dxa"/></w:tcMar></w:tcPr>'
            f'<w:p><w:pPr><w:spacing w:before="0" w:after="35"/></w:pPr>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:b/><w:color w:val="{title_col}"/><w:sz w:val="20"/></w:rPr>'
            f'<w:t xml:space="preserve">{escape(title)}</w:t></w:r></w:p>'
            f'<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="252" w:lineRule="auto"/></w:pPr>'
            f'{_inline_runs(text, size=19, default_color=TEXT_DARK)}</w:p>'
            f'</w:tc></w:tr></w:tbl>'
        )
        self.spacer(75)

    def table(self, headers: list[str], rows: list[list[str]], col_weights: list[float] | None = None) -> None:
        ncols = len(headers)
        if col_weights and len(col_weights) == ncols:
            tot = sum(col_weights)
            widths = [int(round(9360 * w / tot)) for w in col_weights]
            widths[-1] += 9360 - sum(widths)
        else:
            w = 9360 // ncols
            widths = [w] * ncols
            widths[-1] += 9360 - sum(widths)

        grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
        tr_xml = []

        # Header row
        h_cells = []
        for i, h in enumerate(headers):
            h_cells.append(
                f'<w:tc><w:tcPr><w:tcW w:w="{widths[i]}" w:type="dxa"/>'
                f'<w:shd w:val="clear" w:color="auto" w:fill="{BRAND_DARK}"/>'
                f'<w:tcMar><w:top w:w="80" w:type="dxa"/><w:bottom w:w="80" w:type="dxa"/>'
                f'<w:left w:w="110" w:type="dxa"/><w:right w:w="110" w:type="dxa"/></w:tcMar></w:tcPr>'
                f'<w:p><w:pPr><w:spacing w:before="0" w:after="0"/></w:pPr>'
                f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:b/><w:color w:val="FFFFFF"/><w:sz w:val="18"/></w:rPr>'
                f'<w:t xml:space="preserve">{escape(h)}</w:t></w:r></w:p></w:tc>'
            )
        tr_xml.append(f'<w:tr><w:trPr><w:tblHeader/></w:trPr>{"".join(h_cells)}</w:tr>')

        # Body rows
        for r_idx, row in enumerate(rows):
            fill = BG_SOFT if r_idx % 2 == 1 else "FFFFFF"
            b_cells = []
            for i in range(ncols):
                val = row[i] if i < len(row) else ""
                b_cells.append(
                    f'<w:tc><w:tcPr><w:tcW w:w="{widths[i]}" w:type="dxa"/>'
                    f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>'
                    f'<w:tcMar><w:top w:w="65" w:type="dxa"/><w:bottom w:w="65" w:type="dxa"/>'
                    f'<w:left w:w="110" w:type="dxa"/><w:right w:w="110" w:type="dxa"/></w:tcMar></w:tcPr>'
                    f'<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
                    f'{_inline_runs(val, size=18)}</w:p></w:tc>'
                )
            tr_xml.append(f'<w:tr>{"".join(b_cells)}</w:tr>')

        self.blocks.append(
            f'<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/>'
            f'<w:tblBorders>'
            f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{BORDER_LIGHT}"/>'
            f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{BORDER_LIGHT}"/>'
            f'<w:left w:val="single" w:sz="4" w:space="0" w:color="{BORDER_LIGHT}"/>'
            f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{BORDER_LIGHT}"/>'
            f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{BORDER_LIGHT}"/>'
            f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{BORDER_LIGHT}"/>'
            f'</w:tblBorders></w:tblPr><w:tblGrid>{grid}</w:tblGrid>{"".join(tr_xml)}</w:tbl>'
        )
        self.spacer(85)

    def screenshot(self, filename: str, caption: str, width_inches: float = 6.25) -> None:
        img_path = SHOT_DIR / filename
        if not img_path.exists():
            raise FileNotFoundError(f"Missing screenshot: {img_path}")
        w_px, h_px = _png_dimensions(img_path)
        cx = int(width_inches * 914400)
        cy = int(round(cx * h_px / w_px))

        idx = len(self.images) + 1
        rid = f"rIdImg{idx}"
        media_name = f"image{idx}.png"
        self.images.append((rid, media_name, img_path))

        docpr_id = self._docpr_id
        self._docpr_id += 1
        pic_id = self._docpr_id
        self._docpr_id += 1

        drawing_xml = (
            f'<w:drawing>'
            f'<wp:inline distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:effectExtent l="0" t="0" r="0" b="0"/>'
            f'<wp:docPr id="{docpr_id}" name="Picture {idx}" descr="{escape(caption)}"/>'
            f'<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:pic>'
            f'<pic:nvPicPr>'
            f'<pic:cNvPr id="{pic_id}" name="{escape(media_name)}"/>'
            f'<pic:cNvPicPr/>'
            f'</pic:nvPicPr>'
            f'<pic:blipFill>'
            f'<a:blip r:embed="{rid}"/>'
            f'<a:stretch><a:fillRect/></a:stretch>'
            f'</pic:blipFill>'
            f'<pic:spPr>'
            f'<a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            f'<a:ln w="9525"><a:solidFill><a:srgbClr val="CBD5E1"/></a:solidFill></a:ln>'
            f'</pic:spPr>'
            f'</pic:pic>'
            f'</a:graphicData></a:graphic>'
            f'</wp:inline>'
            f'</w:drawing>'
        )

        # Frame screenshot inside a clean single-cell card with caption underneath
        self.blocks.append(
            f'<w:p><w:pPr><w:jc w:val="center"/><w:spacing w:before="80" w:after="40"/><w:keepNext/></w:pPr>'
            f'<w:r>{drawing_xml}</w:r></w:p>'
        )
        self.blocks.append(
            f'<w:p><w:pPr><w:jc w:val="center"/><w:spacing w:before="0" w:after="110"/></w:pPr>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
            f'<w:i/><w:color w:val="{TEXT_MUTED}"/><w:sz w:val="18"/></w:rPr>'
            f'<w:t xml:space="preserve">{escape(caption)}</w:t></w:r></w:p>'
        )

    def save(self, out_path: Path) -> None:
        doc_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document '
            'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            '<w:body>'
            + "".join(self.blocks)
            + '<w:sectPr>'
            '<w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="1080" w:right="1152" w:bottom="1080" w:left="1152" w:header="600" w:footer="600" w:gutter="0"/>'
            '</w:sectPr>'
            '</w:body></w:document>'
        )

        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Default Extension="png" ContentType="image/png"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '</Types>'
        )

        root_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>'
        )

        img_rels = "".join(
            f'<Relationship Id="{rid}" '
            f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
            f'Target="media/{media_name}"/>'
            for rid, media_name, _ in self.images
        )
        doc_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + img_rels
            + '</Relationships>'
        )

        out_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types)
            zf.writestr("_rels/.rels", root_rels)
            zf.writestr("word/document.xml", doc_xml)
            zf.writestr("word/_rels/document.xml.rels", doc_rels)
            for _, media_name, img_path in self.images:
                zf.write(img_path, f"word/media/{media_name}")


def build_guide() -> None:
    doc = DocxBuilder()

    # =========================================================================
    # COVER & RINGKASAN NAVIGASI
    # =========================================================================
    doc.cover_banner()

    doc.p(
        "Dokumen ini merupakan **panduan visual praktis** untuk memahami seluruh tampilan grafik, peta, "
        "tabel, dan indikator peringatan dini pada aplikasi **AI AIR-JAK**. Setiap bab dilengkapi dengan "
        "**tangkapan layar asli (sample screenshot)** langsung dari dashboard aktif, disertai penjelasan "
        "langkah demi langkah dengan bahasa yang ringkas dan mudah dipahami oleh pimpinan (Pemprov DKI), "
        "operator (DLH & Dishub DKI), maupun tim riset."
    )

    doc.table(
        ["Informasi Dokumen", "Keterangan"],
        [
            ["Nama Aplikasi", "**AI AIR-JAK** — Explainable Urban Air Quality Intelligence Platform"],
            ["Cakupan Wilayah", "5 Stasiun AQMS DKI Jakarta (**Bundaran HI**, **Kelapa Gading**, **Jagakarsa**, **Lubang Buaya**, **Kebun Jeruk**)"],
            ["Parameter Polutan", "6 Polutan Utama: **PM2.5**, **PM10**, **NO2**, **SO2**, **CO**, dan **O3**"],
            ["Model AI Terintegrasi", "**GAT-BiLSTM-AT** (6 model independen per polutan) & **Transformer** (multi-polutan)"],
            ["Akses Dashboard Online", "`https://ai-air-jak-b4dpvx5vv8bf6tcdpfzgey.streamlit.app/`"],
            ["Total Menu Terdokumentasi", "6 Menu Utama (11 Sample Screenshot Grafik & Peta Aktual)"],
        ],
        col_weights=[2.5, 5.5],
    )

    doc.h2("Struktur Navigasi Sidebar (Sisi Kiri Layar)")
    doc.p(
        "Di seluruh halaman, panel kiri (**Sidebar**) berfungsi sebagai pusat kendali global dengan 4 bagian:"
    )
    doc.bullet("**Organization Workspace:** Memilih profil instansi (Executive Pemprov DKI, DLH DKI Jakarta, Dishub DKI Jakarta, atau Riset & Akademik). Profil ini menyesuaikan standar baku mutu bawaan (`ISPU KLHK` vs `WHO`) dan modul khusus seperti *Traffic Policy Simulator* untuk Dishub.")
    doc.bullet("**6 Menu Utama:** Berpindah antar halaman — **Map & Overview**, **Spatial Analysis**, **AI Forecast (1–6h)**, **Info Hub (SHAP)**, **Causal / PCMCI**, dan **Workspace & API**.")
    doc.bullet("**Model Engine:** Switch instan antara **GAT-BiLSTM-AT (Per-Pollutant)** dan **Transformer (Multi-Pollutant)** tanpa perlu restart aplikasi.")
    doc.bullet("**Stasiun AQMS & Waktu Observasi:** Menentukan stasiun fokus dan titik waktu awal (`t0`) untuk analisis dan prediksi.")

    doc.table(
        ["No", "Nama Menu", "Fungsi Utama", "Target Pembaca"],
        [
            ["1", "**Map & Overview**", "Pemantauan kondisi 6 polutan, peta zona dispersi 2 km, koridor jalan & pola macet 24 jam.", "Semua Pengguna / Eksekutif"],
            ["2", "**Spatial Analysis**", "Analisis sebaran spasial polutan berbasis kepadatan traffic pada tanggal & jam yang sama.", "DLH DKI & Tata Ruang"],
            ["3", "**AI Forecast (1–6h)**", "Prediksi polusi 1–6 jam ke depan, simulasi skenario macet, dan status peringatan dini.", "DLH DKI & Dishub DKI"],
            ["4", "**Info Hub (SHAP)**", "Menjelaskan fitur apa saja (traffic, cuaca, lag) yang mendorong prediksi naik/turun.", "Analis Data & Peneliti"],
            ["5", "**Causal / PCMCI**", "Menampilkan hubungan sebab-akibat statistik antar variabel pada jeda waktu (lag).", "Tim Riset & Kebijakan"],
            ["6", "**Workspace & API**", "Cek kesiapan sistem, akurasi model AI, graf antar stasiun, dan dokumentasi REST API.", "Tim IT / DevOps / Peneliti"],
        ],
        col_weights=[0.5, 2.0, 4.0, 2.0],
    )

    # =========================================================================
    # BAB 1: MAP & OVERVIEW
    # =========================================================================
    doc.page_break()
    doc.h1(
        "1. Menu Map & Overview",
        "Halaman utama untuk melihat kondisi kualitas udara Jakarta, peta jaringan 5 stasiun AQMS, zona dispersi 2 km, dan profil lalu lintas harian.",
    )

    doc.screenshot(
        "01_map_overview_top.png",
        "Gambar 1. Tampilan atas menu Map & Overview — kontrol filter, grafik ambang batas PM2.5 & PM10, serta Jakarta AQMS Network Map.",
    )

    doc.h2("Cara Membaca Bagian Kiri (Filter & Grafik Ambang Batas Polutan)")
    doc.bullet("**Showing data for & Period of time:** Pilih **All Stations** untuk melihat Jakarta secara keseluruhan, atau pilih satu stasiun (misalnya `Bundaran_HI`) agar peta otomatis melakukan **zoom-in** ke area stasiun tersebut.")
    doc.bullet("**Air Quality Guideline (`ISPU (KLHK)` vs `WHO`):** Mengubah batas warna latar belakang grafik. Pada mode **ISPU (KLHK)**, pita warna dibagi menjadi **Hijau (0–50 = Baik)**, **Oranye/Kuning (50–100 = Sedang)**, dan **Ungu (>100 = Tidak Sehat)**. Mode **WHO** menerapkan batas kesehatan global yang lebih ketat (misal PM2.5 hijau hanya `0–15`).")
    doc.bullet("**Interval (`HOURLY` / `DAILY`) & Metric (`AVERAGE` / `MAX` / `MIN`):** Mengatur apakah garis hitam pada grafik menampilkan rata-rata harian, nilai puncak tertinggi (`MAX`), atau nilai terendah (`MIN`).")
    doc.bullet("**Grafik Garis 6 Polutan:** Bagian atas menampilkan **PM2.5** dan **PM10** sebagai indikator partikulat utama, sedangkan 4 polutan lainnya (**NO2**, **SO2**, **CO**, **O3**) ditampilkan tepat di bawah bagian peta.")

    doc.h2("Cara Membaca Bagian Kanan (Jakarta AQMS Network Map)")
    doc.bullet("**Titik Lingkaran Stasiun:** Warna titik menunjukkan kategori status polutan terpilih (Hijau = Baik, Oranye = Sedang, Ungu = Tinggi). Arahkan kursor (*hover*) untuk melihat rincian seluruh 6 polutan.")
    doc.bullet("**Spatial Dispersion Zones (3 Lapisan Warna):** Bentuk zona mengikuti arah koridor jalan raya utama dalam radius ~2 km dan **ukurannya otomatis membesar/mengecil mengikuti nilai polutan yang dipilih**:\n"
               "• Merah (**High Traffic Impact Core**): Zona inti terdekat dari jalan utama dengan akumulasi emisi tertinggi.\n"
               "• Oranye (**Moderate Dispersion**): Zona penyebaran menengah.\n"
               "• Kuning dengan garis tepi biru (**Outer Coverage**): Batas jangkauan pantauan ~2 km stasiun.")
    doc.bullet("**Checkbox Road Corridors:** Centang untuk memunculkan garis ruas jalan raya utama (mis. Jl. M.H. Thamrin, Jl. Jend. Sudirman) berwarna hijau/kuning/merah sesuai tingkat kemacetannya.")

    doc.screenshot(
        "02_map_overview_traffic_pollutants.png",
        "Gambar 2. Tampilan bawah menu Map & Overview — tabel ringkasan stasiun, daftar koridor jalan radius 2 km, dan grafik pola diurnal traffic 24 jam.",
    )

    doc.h2("Cara Membaca Real Traffic Behaviour (Radius 2 km)")
    doc.bullet("**Tabel Koridor Jalan Utama:** Merinci ruas jalan di sekitar stasiun (maksimal 2 km), kelas jalan (`Arteri CBD`, `Tol`, dll.), kecepatan rata-rata (`Speed km/h`), tingkat kemacetan (`Congestion %`), serta estimasi volume kendaraan per jam.")
    doc.bullet("**Grafik Pola Diurnal Traffic 24 Jam (Weekday vs Weekend):** Membandingkan pola macet **Hari Kerja (garis merah solid)** melawan **Akhir Pekan (garis hijau putus-putus)** dari pukul 00:00 hingga 23:00 WIB.")
    doc.callout(
        "Cara Membaca Angka Congestion > 100% (Indeks TomTom)",
        "Nilai **Congestion (%)** menunjukkan **tambahan waktu tempuh** dibanding kondisi jalan lancar (*free-flow*). "
        "Garis putus-putus horizontal **100%** berarti waktu tempuh **2 kali lebih lama** dari normal. "
        "Pada Gambar 2, puncak kemacetan **Bundaran HI** terjadi saat jam pulang kerja (**Sore, 17:00–19:00 WIB**) "
        "hingga melebihi 120%, jauh lebih tinggi dibanding akhir pekan.",
    )

    # =========================================================================
    # BAB 2: SPATIAL ANALYSIS
    # =========================================================================
    doc.page_break()
    doc.h1(
        "2. Menu Spatial Analysis",
        "Pemodelan sebaran polutan secara kontinu di sekitar stasiun berdasarkan tingkat kepadatan lalu lintas pada tanggal dan jam yang sama.",
    )

    doc.screenshot(
        "03_spatial_analysis_top.png",
        "Gambar 3. Menu Spatial Analysis (atas) — 4 KPI spasial, GIS Heatmap Kontur PM2.5, dan Peta Overlay Jalan & Coverage Area radius 2,0 km.",
    )

    doc.h2("Cara Membaca 4 Kartu KPI Spasial")
    doc.table(
        ["Kartu KPI", "Contoh Nilai (Gambar 3)", "Artinya bagi Pengguna"],
        [
            ["**PEAK PM2.5 (ZONA TRAFFIC)**", "`74.8` *(Range 47.7–74.8, +30.2% koridor)*", "Konsentrasi tertinggi di titik paling padat (*hotspot*) koridor jalan; naik +30,2% dibanding latar belakang tepi area."],
            ["**CONGESTION (18:00 WIB)**", "`95.0%` *(Avg Speed 15.0 km/h)*", "Tingkat kemacetan dan kecepatan kendaraan rata-rata pada tanggal & jam yang sedang dipilih."],
            ["**COVERAGE AREA**", "`12.6 km²` *(Radius 2.0 km × 1 stasiun)*", "Luas cakupan wilayah analisis (rumus luas lingkaran πr², dapat diperluas hingga radius 3,5 km atau 5,0 km)."],
            ["**TRAFFIC IMPACT WEIGHT**", "`45%` *(Gaussian plume + IDW)*", "Bobot sensitivitas pengaruh jalan raya terhadap sebaran polutan (bisa diatur lewat slider `Sensitivitas Pengaruh Traffic`)."],
        ],
        col_weights=[2.4, 2.5, 4.1],
    )

    doc.h2("Cara Membaca GIS Heatmap (Kiri) vs Peta Overlay Jalan (Kanan)")
    doc.bullet("**GIS Heatmap Sebaran (Kiri):** Menampilkan peta kontur garis (*isoline*) dengan sumbu Longitude–Latitude, panah arah Utara (`▲ N`), dan garis hitam ruas jalan utama. Area **Merah pekat** menandai **Hotspot Traffic** di sepanjang ruas jalan padat (mis. koridor Sudirman–Thamrin pukul 18:00 WIB), lalu meluruh ke **Oranye → Kuning → Hijau** saat menjauh dari jalan raya.")
    doc.bullet("**Peta Overlay Jalan & Coverage Area (Kanan):** Menempelkan warna sebaran tersebut secara **semi-transparan** di atas peta jalan Jakarta asli (CARTO Voyager) dilengkapi 3 lingkaran konsentris (**0,5 km**, **1,0 km**, dan **2,0 km**) agar pengguna langsung melihat kelurahan mana yang terdampak (mis. Kebon Kacang, Kebon Melati, Gondangdia, Karet Tengsin).")
    doc.callout(
        "Catatan Penting: Skala Warna Relatif Lokal",
        "Legenda di bawah peta (*Hijau Rendah 47,7 → Merah Hotspot 74,8*) adalah **skala relatif lokal** untuk jam tersebut "
        "agar perbedaan titik terbersih dan titik terpadat di sekitar stasiun terlihat jelas secara visual. "
        "Untuk status aman/bahaya absolut (ISPU/WHO), tetap lihat angkanya atau gunakan menu **Map & Overview**.",
    )

    doc.screenshot(
        "04_spatial_analysis_bottom.png",
        "Gambar 4. Menu Spatial Analysis (bawah) — grafik korelasi 24 jam (polutan vs traffic), tabel ring coverage, dan matriks jarak antar stasiun AQMS.",
    )

    doc.h2("Cara Membaca Grafik Korelasi 24 Jam, Ring Coverage & Matriks Jarak")
    doc.bullet("**Korelasi Jam Sama (Kiri):** Menggabungkan **batang oranye** (Congestion % per jam) dengan **garis gelap bertitik merah** (nilai polutan terukur pada hari yang sama). Garis vertikal merah putus-putus menandai jam yang sedang dianalisis (`18:00 WIB`), memudahkan pembaca melihat apakah lonjakan polusi terjadi bersamaan atau tertunda 1–2 jam setelah puncak macet.")
    doc.bullet("**Tabel Ring Coverage (Kanan Atas):** Memecah rata-rata dan puncak polutan berdasarkan cincin jarak dari stasiun (`0.0–0.5 km`, `0.5–1.0 km`, `1.0–2.0 km`). Semakin jauh dari pusat koridor padat, umumnya *Mean PM2.5* dan *Traffic Index* semakin menurun.")
    doc.bullet("**Matriks Jarak Antar Stasiun AQMS (Kanan Bawah):** Menunjukkan jarak lurus (km) antar 5 stasiun (mis. **Bundaran HI ↔ Kebun Jeruk = 7,8 km**, sedangkan **Kelapa Gading ↔ Jagakarsa = 24,2 km**). Berguna untuk menilai kerapatan jaringan sensor AQMS DKI Jakarta.")

    # =========================================================================
    # BAB 3: AI FORECAST (1-6H)
    # =========================================================================
    doc.page_break()
    doc.h1(
        "3. Menu AI Forecast (1–6h)",
        "Prakiraan kualitas udara 1 hingga 6 jam ke depan secara rekursif, simulasi dampak kemacetan/intervensi lalu lintas, dan sistem peringatan dini.",
    )

    doc.screenshot(
        "05_ai_forecast_top.png",
        "Gambar 5. Menu AI Forecast 1–6 Jam (atas) — 4 kartu KPI peringatan dini, banner rekomendasi operasional, dan grafik dual-axis 1–6 jam ke depan.",
    )

    doc.h2("Arti 4 Kartu KPI Forecast (Sangat Penting untuk Presentasi)")
    doc.table(
        ["Kartu KPI", "Contoh (Gambar 5)", "Penjelasan Mudah Dipahami"],
        [
            ["**PEAK PM2.5 (1–6H)**", "`37.2` *(Low • t+6h / 05:00 WIB)*", "Nilai **puncak tertinggi** polutan yang diprediksi dalam 1–6 jam ke depan, lengkap dengan kategori risiko dan jam terjadinya puncak."],
            ["**DAMPAK TRAFFIC (Δ VS BASELINE)**", "`-0.37` *(Rata-rata -1.1%)*", "Rata-rata selisih (`Δ`) antara **Prediksi Skenario Traffic** dikurangi **Prediksi Baseline Normal**. Positif (`+`) artinya macet menaikkan polusi."],
            ["**PEAK TRAFFIC (1–6H)**", "`38.9%` *(Min Speed 18.0 km/h)*", "Kemacetan **tertinggi** dan kecepatan kendaraan **terlambat** yang diproyeksikan selama rentang forecast 1–6 jam."],
            ["**EARLY WARNING STATUS**", "`AMAN` *(Origin: 30 Nov 23:00)*", "Level peringatan operasional (**AMAN**, **NORMAL–PANTAU**, **WASPADA**, **SIAGA**) hasil gabungan puncak polutan & puncak kemacetan."],
        ],
        col_weights=[2.3, 2.3, 4.4],
    )

    doc.callout(
        "Kenapa Dampak Traffic Bisa Kecil atau Negatif (-0.37) Saat Skenario +40% Macet?",
        "Pada Gambar 5, titik waktu awal (`Origin`) adalah **23:00 WIB**, sehingga 1–6 jam ke depan adalah **dini hari (00:00–05:00 WIB)** "
        "saat arus lalu lintas normal sangat sepi (+40% dari angka kecil tetap kecil). Selain itu, model AI belajar secara non-linear dari "
        "22 fitur di mana **polutan 1 jam sebelumnya (`lag-1`) dan meteorologi** memiliki bobot dominan. Untuk melihat simulasi kemacetan yang "
        "lebih kuat, ubah waktu awal di sidebar ke jam sibuk sore (**15:00–17:00 WIB**).",
        warn=True,
    )

    doc.h2("Cara Membaca Grafik Dual-Axis Forecast 1–6 Jam")
    doc.bullet("**Garis Abu-Abu (`Observed 12h terakhir`):** Riwayat polutan aktual selama 12 jam sebelum garis vertikal putus-putus (`t0`).")
    doc.bullet("**Garis Hijau Putus-Putus (`Forecast Baseline`):** Prediksi polutan 1–6 jam ke depan jika lalu lintas berjalan mengikuti pola normal.")
    doc.bullet("**Garis Merah Tebal (`Forecast Skenario Traffic`):** Prediksi polutan jika skenario yang dipilih terjadi (mis. *Lonjakan Macet +40%*, *Kemacetan Ekstrem +80%*, atau *Intervensi Dishub -30%*).")
    doc.bullet("**Arsiran Merah Muda (`Rentang Ketidakpastian`):** Batas atas & bawah estimasi eror model yang wajar melebar seiring bertambahnya jam prediksi (`t+1h` paling presisi, `t+6h` paling lebar).")
    doc.bullet("**Batang Kuning/Oranye (Sumbu Kanan):** Proyeksi tingkat kemacetan (`Traffic Congestion %`) per jam.")

    doc.screenshot(
        "06_ai_forecast_bottom.png",
        "Gambar 6. Menu AI Forecast 1–6 Jam (bawah) — tabel prakiraan 6 polutan per jam, grafik dampak traffic lintas 6 polutan, dan snapshot t0.",
    )

    doc.h2("Aturan Level Early Warning & Tabel Prakiraan")
    doc.table(
        ["Status", "Kriteria Pemicu", "Rekomendasi Tindakan Operasional"],
        [
            ["**SIAGA**", "Risiko Polutan **Very High** ATAU Peak Traffic **≥ 90%**", "Aktivasi rekayasa lalu lintas Dishub (pengalihan arus / optimasi ATCS) dan peringatan publik DLH DKI."],
            ["**WASPADA**", "Risiko Polutan **High** ATAU Peak Traffic **≥ 60%**", "Pemantauan intensif koridor 2 km dan imbauan kesehatan untuk kelompok rentan."],
            ["**NORMAL – PANTAU**", "Risiko Polutan **Moderate** (Traffic < 60%)", "Pemantauan rutin stasiun AQMS dan kelancaran arus lalu lintas."],
            ["**AMAN**", "Risiko Polutan **Low** dan Traffic **< 60%**", "Kualitas udara terkendali; tidak diperlukan intervensi darurat."],
        ],
        col_weights=[1.8, 3.0, 4.2],
    )
    doc.bullet("**Grafik Dampak Traffic pada 6 Polutan (Gambar 6 kanan):** Memudahkan perbandingan polutan mana yang paling sensitif terhadap skenario macet — batang **Merah (ke kanan)** berarti naik dibanding baseline (seperti `PM10`, `NO2`, `CO`), sedangkan **Hijau (ke kiri)** berarti sedikit turun.")
    doc.bullet("**Export 1–6h Forecast (CSV):** Mengunduh seluruh tabel prakiraan jam-per-jam ke format Excel/CSV untuk laporan rapat.")

    # =========================================================================
    # BAB 4: INFO HUB (SHAP)
    # =========================================================================
    doc.page_break()
    doc.h1(
        "4. Menu Info Hub (SHAP)",
        "Explainable AI (XAI) untuk membuka 'kotak hitam' model — menjelaskan faktor apa yang paling memengaruhi prediksi kualitas udara.",
    )

    doc.screenshot(
        "07_info_hub_shap.png",
        "Gambar 7. Menu Info Hub (SHAP) — Grouped Signed-SHAP untuk model GAT-BiLSTM-AT (kiri: besaran pengaruh, kanan: arah menaikkan/menurunkan).",
    )

    doc.h2("Cara Membaca Dua Grafik Grouped Signed-SHAP")
    doc.p(
        "Saat engine **GAT-BiLSTM-AT** aktif, halaman ini menampilkan **dua grafik berdampingan** yang dapat dipilih per stasiun atau agregat 5 stasiun:"
    )
    doc.bullet("**Grafik Kiri — Magnitude (`Mean |SHAP|`):** Menunjukkan **seberapa besar bobot pengaruh** suatu kelompok fitur terhadap prediksi model, tanpa memandang arah. Semakin panjang batang ke kanan, semakin penting fitur tersebut. Pada Gambar 7 (`PM10` di Bundaran HI), pendorong utamanya adalah **riwayat PM10 sebelumnya**, diikuti **Vehicle Number (volume kendaraan)**, **Hour of Day**, dan **arah/kecepatan angin**.")
    doc.bullet("**Grafik Kanan — Direction (`Mean Signed SHAP`):** Menunjukkan **arah pengaruh** fitur tersebut terhadap prediksi:\n"
               "• **Batang Merah (ke kanan / positif):** Fitur cenderung **menaikkan** konsentrasi polutan (contoh pada Gambar 7: *Vehicle Number* dan *Speed* bertanda merah positif).\n"
               "• **Batang Hijau Tua (ke kiri / negatif):** Fitur cenderung **menurunkan** konsentrasi polutan (contoh: *Wind Direction / dispersi angin* dan *Hour of Day* tertentu).")
    doc.callout(
        "Batasan Interpretasi Ilmiah",
        "Nilai SHAP menjelaskan **bagaimana model AI menggunakan fitur** untuk menghasilkan prediksi (asosiasi pada skala terstandarisasi), "
        "sehingga sangat kuat untuk audit transparansi model, namun **tidak otomatis membuktikan kausalitas fisik tunggal** tanpa uji kausalitas (lihat Bab 5).",
    )

    # =========================================================================
    # BAB 5: CAUSAL / PCMCI
    # =========================================================================
    doc.page_break()
    doc.h1(
        "5. Menu Causal / PCMCI",
        "Analisis hubungan kausalitas kondisional berbasis jeda waktu (lag) menggunakan metode PCMCI (Peter & Clark Momentary Conditional Independence).",
    )

    doc.screenshot(
        "08_causal_pcmci.png",
        "Gambar 8. Menu Causal / PCMCI — grafik kekuatan hubungan kondisional lag-1 dan tabel signifikansi statistik antar variabel.",
    )

    doc.h2("Cara Membaca Grafik & Tabel PCMCI")
    doc.p(
        "Berbeda dengan korelasi biasa atau SHAP, metode **PCMCI** menyaring hubungan semu (*spurious correlation*) dengan menguji apakah variabel sumber pada jam sebelumnya (`Lag_h = 1`) masih memengaruhi polutan target setelah mengontrol variabel lainnya."
    )
    doc.bullet("**Batang ke Kanan (`Mean_Strength` Positif):** Kenaikan variabel sumber pada 1 jam sebelumnya berasosiasi dengan kenaikan polutan target.")
    doc.bullet("**Batang ke Kiri (`Mean_Strength` Negatif):** Kenaikan variabel sumber berasosiasi dengan **penurunan** polutan target. Pada Gambar 8, `Wind Speed` memiliki kekuatan negatif (`-0.05`, `p = 0.0251`) terhadap `PM10`, konsisten secara fisik bahwa angin lebih kencang membantu menyapu/mendispersikan partikulat debu.")
    doc.table(
        ["Kolom Tabel", "Arti Singkat"],
        [
            ["`Source` → `Target`", "Variabel pendorong (`Source`) yang diuji pengaruhnya terhadap polutan (`Target`)."],
            ["`Lag_h`", "Jeda waktu (dalam jam) sebelum efek terlihat pada polutan target."],
            ["`Stations_Significant`", "Jumlah stasiun AQMS (dari 5 stasiun) yang menunjukkan hubungan signifikan secara statistik."],
            ["`Mean_Strength`", "Rata-rata kekuatan hubungan parsial (positif = searah, negatif = berlawanan arah)."],
            ["`Mean_p_value`", "Tingkat signifikansi statistik; nilai `< 0.05` menunjukkan hubungan yang kuat secara statistik (bukan kebetulan)."],
        ],
        col_weights=[2.4, 6.6],
    )

    # =========================================================================
    # BAB 6: WORKSPACE & API
    # =========================================================================
    doc.page_break()
    doc.h1(
        "6. Menu Workspace & API",
        "Pusat tata kelola SaaS multi-tenant, validasi akurasi model AI, graf relasi spasial antar 5 stasiun, dan dokumentasi integrasi REST API.",
    )

    doc.screenshot(
        "09_workspace_readiness.png",
        "Gambar 9. Menu Workspace & API — Tab System Readiness menampilkan status tenant aktif, model engine, backend data, dan daftar cek kesiapan.",
    )

    doc.h2("Tab 1: System Readiness")
    doc.bullet("**4 Kartu Status Atas:** Memastikan workspace instansi aktif (`Executive Pemprov DKI`), paket layanan (`Enterprise Gov`), engine AI (`GAT-BiLSTM-AT`), dan sumber data aktif (`CSV` atau `POSTGRES`).")
    doc.bullet("**Tabel Platform Check:** Memverifikasi secara real-time bahwa artefak 6 model GAT-BiLSTM-AT, bobot Transformer `.h5`, 22 fitur riset, 5 stasiun AQMS, serta keluaran SHAP & PCMCI seluruhnya valid (`True`).")

    doc.screenshot(
        "10_workspace_models.png",
        "Gambar 10. Menu Workspace & API — Tab Model Validation & Graph menampilkan akurasi uji (RMSE, MAE, R², sMAPE) dan Spatial Graph Attention Prior.",
    )

    doc.h2("Tab 2: Model Validation & Graph")
    doc.bullet("**Tabel Metrik Evaluasi (`metric_overall.csv` & Per-Pollutant):** Menampilkan kinerja pengujian (*held-out test set*, 60.198 observasi) untuk masing-masing 6 model polutan GAT-BiLSTM-AT:\n"
               "• **`R²` (Koefisien Determinasi):** Semakin mendekati `1.00`, semakin akurat model (Macro R² = **0.9195**; khusus `PM10` mencapai **0.964**, `O3` **0.9399**, `NO2` **0.94**, `PM2.5` **0.9179**).\n"
               "• **`RMSE` & `MAE`:** Rata-rata besaran selisih prediksi vs data aktual (semakin kecil semakin baik).\n"
               "• **`sMAPE (%)`:** Persentase eror relatif simetris.")
    doc.bullet("**Spatial Graph Attention Prior Matrix (Heatmap 5×5):** Menunjukkan bobot keterkaitan spasial antar 5 stasiun AQMS yang digunakan lapisan *Graph Attention Network (GAT)*. Kotak berwarna **Teal gelap (mendekati 1.0)** menandakan dua stasiun memiliki kedekatan/keterkaitan pola udara yang kuat sehingga saling bertukar informasi saat memprediksi.")

    doc.screenshot(
        "11_workspace_api.png",
        "Gambar 11. Menu Workspace & API — Tab SaaS API & Connectors menampilkan daftar endpoint REST API Gateway, link Swagger UI, dan contoh perintah cURL.",
    )

    doc.h2("Tab 3: SaaS API & Connectors")
    doc.bullet("**Swagger Interactive API Docs:** Menampilkan alamat dokumentasi interaktif FastAPI (`/docs`) untuk menguji 12 endpoint secara langsung.")
    doc.bullet("**Daftar Endpoint `/api/v1/*`:** Merangkum jalur API untuk cek kesehatan layanan (`/health`), daftar tenant & stasiun, query observasi terbaru, serta pemicu ingestion 4 sumber data (**ERA5 Copernicus**, **TomTom Traffic**, **AQMS DLH/KLHK**, **Dishub DKI**) dan pipeline ETL lengkap (`/api/v1/etl/run-all`).")
    doc.bullet("**Contoh cURL:** Siap disalin untuk integrasi sistem eksternal (Command Center Pemprov DKI / JAKI / sistem internal DLH) dengan header keamanan `X-API-Key`.")

    # =========================================================================
    # BAB 7: KAMUS SINGKAT PEMBACAAN CEPAT
    # =========================================================================
    doc.page_break()
    doc.h1(
        "7. Ringkasan Cepat (Cheat Sheet Membaca Dashboard)",
        "Panduan 1 menit untuk membaca seluruh indikator utama saat rapat pimpinan atau pemantauan harian.",
    )

    doc.table(
        ["Jika Anda Ingin Mengetahui...", "Buka Menu Ini", "Lihat Bagian / Grafik Ini"],
        [
            ["Apakah udara hari ini aman menurut standar KLHK atau WHO?", "**Map & Overview**", "Grafik 6 polutan (posisi garis pada pita Hijau / Oranye / Ungu)."],
            ["Area 2 km di sekitar stasiun mana yang paling terdampak macet?", "**Map & Overview** atau **Spatial Analysis**", "Zona Dispersi Spasial & GIS Heatmap (area berwarna Merah = *Hotspot Traffic*)."],
            ["Jam berapa kemacetan di sekitar stasiun paling parah?", "**Map & Overview**", "Grafik **Pola Diurnal Traffic 24 Jam** (garis merah Hari Kerja vs hijau Akhir Pekan)."],
            ["Berapa puncak polusi 1–6 jam lagi dan apakah perlu siaga?", "**AI Forecast (1–6h)**", "4 Kartu KPI (**Peak**, **Dampak Traffic**, **Peak Traffic**, **Early Warning Status**) & Grafik Dual-Axis."],
            ["Faktor apa yang paling menaikkan atau menurunkan polusi?", "**Info Hub (SHAP)**", "Grafik **Magnitude** (panjang batang) & **Direction** (Merah = naikkan, Hijau = turunkan)."],
            ["Apakah angin atau traffic terbukti berpengaruh pada jeda 1 jam?", "**Causal / PCMCI**", "Grafik **Aggregated lag-1 PCMCI** & kolom `Mean_p_value < 0.05`."],
            ["Seberapa akurat model AI yang dipakai & bagaimana integrasi API?", "**Workspace & API**", "Tab **Model Validation & Graph** (`R²`, `RMSE`) & Tab **SaaS API & Connectors**."],
        ],
        col_weights=[3.5, 2.2, 3.6],
    )

    doc.callout(
        "Tips Presentasi & Demo Langsung",
        "1. Mulai dari **Map & Overview** (pilih `Bundaran_HI` lalu ganti polutan `PM2.5` ke `CO` untuk menunjukkan zona dispersi berubah dinamis).\n"
        "2. Lanjut ke **Spatial Analysis** (set jam `18:00 WIB` untuk memperlihatkan *hotspot* jam pulang kerja di GIS Heatmap & Peta Overlay).\n"
        "3. Tunjukkan **AI Forecast (1–6h)** (bandingkan skenario *Baseline*, *Lonjakan Macet +40%*, dan *Intervensi Dishub -30%*).\n"
        "4. Tutup dengan **Info Hub (SHAP)** & **Workspace & API** untuk membuktikan transparansi AI (`R² = 0.92`) dan kesiapan integrasi SaaS/API.",
    )

    doc.save(OUT_DOCX)
    print(f"Generated {OUT_DOCX} ({OUT_DOCX.stat().st_size // 1024} KB, {len(doc.images)} embedded PNG screenshots)")


if __name__ == "__main__":
    build_guide()
