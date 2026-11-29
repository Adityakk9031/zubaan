"""PDFs: BOCW 90-day certificate, one-page deal summary, BSA Section 63 Part A template.

Indic text needs real fonts + shaping (conjuncts). We use fpdf2 with HarfBuzz shaping and
per-glyph fallback: Noto Sans (Latin) -> Noto Sans Devanagari / Oriya / Bengali.

Fonts are looked up in FONT_DIR (default backend/fonts, filled by scripts/fetch_fonts.sh),
then common system locations. If no Unicode font is found, non-Latin text is dropped
(the PDF still renders, English only) and a warning is logged.
"""
from __future__ import annotations

import logging
import os
from datetime import date
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from .config import BACKEND_DIR

log = logging.getLogger(__name__)

FONT_DIR = Path(os.getenv("FONT_DIR", BACKEND_DIR / "fonts"))
SYSTEM_DIRS = [Path("/usr/share/fonts/truetype/noto"), Path("/usr/share/fonts/noto"), Path("/Library/Fonts"),
               Path("/System/Library/Fonts/Supplemental")]
NOTO = {
    "latin": "NotoSans-Regular.ttf", "latin_b": "NotoSans-Bold.ttf",
    "deva": "NotoSansDevanagari-Regular.ttf", "odia": "NotoSansOriya-Regular.ttf", "beng": "NotoSansBengali-Regular.ttf",
}
ALL_IN_ONE = ["Arial Unicode.ttf"]  # macOS: covers Latin + Devanagari + Odia + Bengali (good enough locally)

BRAND = (194, 65, 12)
INK = (29, 27, 22)
MUTED = (107, 100, 87)
SOFT = (253, 231, 214)
LINE = (232, 222, 203)

LABOURLINE = "India Labourline 1800-1800-999"


def _find(name: str) -> Path | None:
    for d in [FONT_DIR, *SYSTEM_DIRS]:
        p = d / name
        if p.exists():
            return p
    return None


class ZPdf(FPDF):
    """A4 page with a brand band, bilingual helpers and Unicode-safe text."""

    def __init__(self, title: str, subtitle: str = ""):
        super().__init__(format="A4")
        self.doc_title, self.doc_subtitle = title, subtitle
        self.unicode = self._setup_fonts()
        self.set_auto_page_break(True, margin=18)
        self.set_margins(16, 16, 16)
        self.add_page()

    # ── fonts ──────────────────────────────────────────────────────────
    def _setup_fonts(self) -> bool:
        latin = _find(NOTO["latin"])
        if latin:
            self.add_font("Z", "", str(latin))
            self.add_font("Z", "B", str(_find(NOTO["latin_b"]) or latin))
            fallbacks = []
            for key in ("deva", "odia", "beng"):
                p = _find(NOTO[key])
                if p:
                    self.add_font(key, "", str(p))
                    self.add_font(key, "B", str(p))
                    fallbacks.append(key)
            if len(fallbacks) < 3:
                log.warning("some Indic fonts missing (have %s); run scripts/fetch_fonts.sh", fallbacks)
            self.set_fallback_fonts(fallbacks, exact_match=False)
        else:
            one = next((p for p in (_find(n) for n in ALL_IN_ONE) if p), None)
            if not one:
                log.warning("no Unicode font found; PDFs will be English only. Run scripts/fetch_fonts.sh")
                self.font_family_main = "helvetica"
                return False
            self.add_font("Z", "", str(one))
            self.add_font("Z", "B", str(one))
        try:
            self.set_text_shaping(True)
        except Exception as e:  # uharfbuzz missing
            log.warning("text shaping unavailable (%s); Indic text may render unjoined", e)
        return True

    def font(self, size: float, bold: bool = False, color=INK) -> None:
        self.set_font("Z" if self.unicode else "helvetica", "B" if bold else "", size)
        self.set_text_color(*color)

    def t(self, text) -> str:
        s = "" if text is None else str(text)
        if self.unicode:
            return s
        return s.encode("latin-1", "ignore").decode("latin-1").strip() or "-"

    # ── layout ─────────────────────────────────────────────────────────
    def header(self) -> None:
        self.set_fill_color(*BRAND)
        self.rect(0, 0, self.w, 24, "F")
        self.set_xy(16, 6)
        self.font(15, True, (255, 255, 255))
        self.cell(0, 7, self.t(self.doc_title), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        if self.doc_subtitle:
            self.set_x(16)
            self.font(9, False, (255, 237, 222))
            self.cell(0, 5, self.t(self.doc_subtitle))
        self.set_y(30)

    def footer(self) -> None:
        self.set_y(-13)
        self.font(8, False, MUTED)
        self.cell(0, 5, self.t(f"Zubaan  ·  {date.today().isoformat()}  ·  {LABOURLINE}  ·  page {self.page_no()}"),
                  align="C")

    def h2(self, text: str) -> None:
        self.ln(2)
        self.font(12, True, BRAND)
        self.multi_cell(0, 7, self.t(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_draw_color(*LINE)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(2)

    def para(self, text: str, size: float = 10, color=INK) -> None:
        self.font(size, False, color)
        self.multi_cell(0, size * 0.55, self.t(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(1)

    def rows(self, items: list[tuple[str, object]], label_w: float = 62) -> None:
        """Two-column label/value table; labels may be bilingual."""
        for i, (label, value) in enumerate(items):
            y = self.get_y()
            if y > self.h - 30:
                self.add_page()
                y = self.get_y()
            if i % 2 == 0:
                self.set_fill_color(255, 248, 238)
            else:
                self.set_fill_color(255, 255, 255)
            self.font(9, False, MUTED)
            self.multi_cell(label_w, 6.5, self.t(label), fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            y_after_label = self.get_y()
            self.set_xy(self.l_margin + label_w, y)
            self.font(10.5, True)
            self.multi_cell(0, 6.5, self.t("—" if value in (None, "") else value), fill=True,
                            new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            self.set_y(max(self.get_y(), y_after_label))

    def boxed(self, text: str, size: float = 9) -> None:
        self.set_fill_color(*SOFT)
        self.font(size, False, INK)
        self.multi_cell(0, size * 0.6, self.t(text), fill=True, padding=3, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(2)

    def signature(self, label: str, extra: str = "", width: float = 85) -> None:
        x, y = self.get_x(), self.get_y()
        self.set_draw_color(*INK)
        self.line(x, y + 16, x + width - 6, y + 16)
        self.set_xy(x, y + 17)
        self.font(9, True)
        self.cell(width - 6, 5, self.t(label))
        if extra:
            self.set_xy(x, y + 22)
            self.font(8, False, MUTED)
            self.multi_cell(width - 6, 4, self.t(extra))
        self.set_xy(x + width, y)

    def watermark(self, text: str) -> None:
        self.font(48, True, (240, 200, 180))
        cx, cy = self.w / 2, self.h * 0.72          # lower half, clear of the certification text
        with self.rotation(25, cx, cy):
            self.text(cx - 75, cy, self.t(text))

    def bytes(self) -> bytes:
        return bytes(self.output())
