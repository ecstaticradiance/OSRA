"""PDF-экспорт журнала доказательств (через fpdf2, без GTK зависимостей)."""
import os
from typing import List, Dict, Any

from fpdf import FPDF

_FONT_DIR = "C:/Windows/Fonts"
_FONT_REGULAR = os.path.join(_FONT_DIR, "DejaVuSans.ttf")
_FONT_BOLD = os.path.join(_FONT_DIR, "DejaVuSans-Bold.ttf")


def _try_font(pdf: FPDF, family: str, style: str, path: str) -> bool:
    if not os.path.exists(path):
        return False
    try:
        pdf.add_font(family, style, path)
        return True
    except Exception:
        return False


class _PdfBuilder:
    """Обёртка FPDF с безопасными multi_cell (явная ширина + сброс x)."""

    def __init__(self):
        self.pdf = FPDF()
        self.pdf.set_auto_page_break(auto=True, margin=14)
        self.W = self.pdf.w - self.pdf.l_margin - self.pdf.r_margin

        ok_reg = _try_font(self.pdf, "Arial", "", _FONT_REGULAR)
        ok_bold = _try_font(self.pdf, "Arial", "B", _FONT_BOLD)
        if not ok_reg:
            self.pdf.add_font("Arial", "", _FONT_REGULAR)
        if not ok_bold:
            self.pdf.add_font("Arial", "B", _FONT_REGULAR)

    def font(self, size=10, bold=False, color=None):
        self.pdf.set_font("Arial", "B" if bold else "", size)
        if color:
            self.pdf.set_text_color(*color)
        else:
            self.pdf.set_text_color(0, 0, 0)

    def write(self, text, h=5.5, size=10, bold=False, color=None):
        self.font(size, bold, color)
        self.pdf.set_x(self.pdf.l_margin)
        self.pdf.multi_cell(self.W, h, str(text))

    def header(self, text, size=11, color=(29, 78, 216)):
        self.write(text, h=7, size=size, bold=True, color=color)

    def line(self):
        y = self.pdf.get_y()
        if y > self.pdf.h - 20:
            self.pdf.add_page()
            y = self.pdf.get_y()
        self.pdf.set_draw_color(200, 200, 200)
        self.pdf.line(10, y, 200, y)
        self.pdf.ln(4)


def ledger_to_pdf(entries: List[Dict[str, Any]]) -> bytes:
    """Генерирует PDF-отчёт по записям журнала."""
    b = _PdfBuilder()
    pdf = b.pdf
    W = b.W

    # титул
    pdf.add_page()
    pdf.set_fill_color(13, 23, 42)
    pdf.rect(0, 0, 210, 24, "F")
    b.header("ADVISOR OSRA — ЖУРНАЛ ДОКАЗАТЕЛЬСТВ", size=15, color=(255, 255, 255))
    b.write("Гибридная волново-семантическая архитектура (WSRA/OSRA)", size=9, color=(220, 220, 220))
    pdf.ln(6)

    for e in entries:
        idx = e.get("index")
        ts = e.get("timestamp", "")
        payload = e.get("payload", {}) or {}
        msg = payload.get("message", "")
        pkg = payload.get("provenance_package") or {}
        sym = pkg.get("symbolic_proof") or {}
        phys = pkg.get("physical_proof") or {}
        steps = payload.get("steps", []) or []
        verdict = sym.get("final_verdict", "—")
        R = sym.get("kuramoto_resonance")
        source = sym.get("source")
        dest = sym.get("destination")

        b.header(f"Запись #{idx}  |  {ts}")
        b.write(f"Вопрос: {msg}", size=10)

        b.write(f"Связь: {source} → {dest}", size=10, bold=True)

        if verdict == "VIOLATION":
            vcolor = (220, 38, 38)
        elif verdict in ("OK", "COMPLIANT"):
            vcolor = (22, 163, 74)
        else:
            vcolor = (180, 120, 10)
        b.write(f"Вердикт: {verdict}", size=10, bold=True, color=vcolor)

        if R is not None:
            b.write(f"Осцилляторный резонанс (S0): R = {R}", size=10)
        window = sym.get("oscilatory_active_window_size")
        if window:
            b.write(f"Активное окно S0: {window} узлов", size=10)
        b.write(f"Путей найдено: {sym.get('total_paths', 0)}", size=10)
        b.write(
            f"Степени: src={sym.get('degree_source')}, dst={sym.get('degree_destination')}",
            size=10,
        )

        # физический след
        b.write("Физическое доказательство (Kuramoto RK4):", size=10, bold=True)
        solver = phys.get("solver_params") or {}
        b.write(
            f"  dt={solver.get('dt')}, steps={solver.get('steps')}, "
            f"K0={solver.get('K0')}, engine={solver.get('engine')}",
            size=9, h=4.5,
        )
        b.write(f"  code_hash={phys.get('code_hash')}", size=9, h=4.5)
        b.write(f"  фазы (первые 5): {phys.get('sample_phases')}", size=9, h=4.5)

        # шаги
        if steps:
            b.write("Шаги агента:", size=10, bold=True)
            for s in steps:
                b.write(f"  • {s.get('step')}", size=9, h=4.5)

        # хэш/подпись
        pdf.ln(2)
        b.write(f"Хэш (SHA-256): {e.get('hash', '')}", size=8, h=4.5, color=(100, 100, 100))
        b.write(
            f"Подпись (Ed25519): {e.get('signature', '')[:24]}...",
            size=8, h=4.5, color=(100, 100, 100),
        )
        pdf.ln(3)
        b.line()

    return bytes(pdf.output())
