"""Exportadores corporativos de Benchline GeoLab v1.3.0:
- 3 estilos seleccionables para PDF y Excel (.xlsx):
  1. iso_17025: Informe Corporativo Acreditado ISO/IEC 17025 (Carta de entrega opcional + hojas por ensayo + fotos + 4 firmas).
  2. sgi_invias: Formato SGI Consultoría INVIAS / Pavimentos (Encabezado SGI + tabla de equipos + tablas/gráficas + fotos + firmas).
  3. benchline_compact: Resumen Ejecutivo Benchline (panel 4 gráficas 240 DPI + logos + fotos + firmas).
- Cuadro Resumen General de Resultados de Laboratorio multi-muestra (PDF Carta Apaisada + Excel formulado con promedios/mín/máx).
- Normativa actualizada INVIAS 2022 (INV E-22) y ASTM vigentes (incluye Compresión Inconfinada INV E-152-22 y Relaciones de Fases).
- Puente de material hacia Benchline Slope.
"""

from __future__ import annotations

import io
import os
import tempfile
from pathlib import Path
from typing import Any

from geolab.config import DATA_DIR

if "MPLCONFIGDIR" not in os.environ:
    _mpl_dir = DATA_DIR / "mpl_cache"
    try:
        _mpl_dir.mkdir(parents=True, exist_ok=True)
        os.environ["MPLCONFIGDIR"] = str(_mpl_dir)
    except OSError:
        os.environ["MPLCONFIGDIR"] = tempfile.gettempdir()

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
from fpdf import FPDF, XPos, YPos
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from geolab.db.database import DEFAULT_LAB_REPORT_CONFIG, merge_lab_config
from geolab.exports.lab_orders import decode_data_uri_image, place_pdf_image_fit


def _pdf_safe(txt: Any) -> str:
    s = str(txt or "")
    for k, v in {
        "—": "-", "–": "-", "°": " deg", "·": "|", "µ": "u", "σ": "sigma",
        "φ": "phi", "τ": "tau", "γ": "gamma", "±": "+/-", "≥": ">=", "≤": "<=", "×": "x",
    }.items():
        s = s.replace(k, v)
    return s.encode("latin-1", "replace").decode("latin-1")


# ==============================================================================
# GRÁFICAS CIENTÍFICAS DE ALTA RESOLUCIÓN (240 DPI)
# ==============================================================================

def _plot_grad_and_atterberg_png(sample: dict[str, Any], res: dict[str, Any]) -> bytes:
    cl = res["classification"]
    att = cl["atterberg"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.8, 3.05), dpi=240)

    svs = sorted([s for s in (sample.get("sieves") or []) if float(s.get("mm") or 0) > 0], key=lambda x: float(x["mm"]))
    if svs:
        ax1.semilogx([float(s["mm"]) for s in svs], [float(s["pct_pass"]) for s in svs], marker="o", markersize=4.5, color="#145388", linewidth=1.8)
        ax1.fill_between([float(s["mm"]) for s in svs], [float(s["pct_pass"]) for s in svs], color="#145388", alpha=0.09)
        ax1.invert_xaxis()
    ax1.set_title(f"Curva Granulométrica ({cl['uscs']} / {cl['aashto']})", fontsize=8.5, fontweight="bold")
    ax1.set_xlabel("Abertura / Diámetro de partícula (mm)", fontsize=7.5)
    ax1.set_ylabel("% Que Pasa", fontsize=7.5)
    ax1.set_ylim(0, 105)
    ax1.grid(True, which="both", linestyle=":", alpha=0.55)
    ax1.tick_params(labelsize=7)

    # Carta de Plasticidad de Casagrande
    ax2.plot([20, 100], [0, 58.4], color="#0d4f43", linewidth=1.6, label="Línea A")
    ax2.plot([8, 80], [0, 64.8], color="#64748b", linestyle="--", linewidth=1.1, label="Línea U")
    ax2.axvline(50, color="#94a3b8", linestyle=":", linewidth=1.0)
    ax2.scatter([att["ll_pct"]], [att["pi_pct"]], color="#b91c1c", s=45, zorder=5, label=f"Muestra ({cl['uscs']})")
    ax2.set_xlim(0, 100)
    ax2.set_ylim(0, 65)
    ax2.set_title(f"Carta de Casagrande (LL={att['ll_pct']}% · IP={att['pi_pct']}%)", fontsize=8.5, fontweight="bold")
    ax2.set_xlabel("Límite Líquido LL (%)", fontsize=7.5)
    ax2.set_ylabel("Índice de Plasticidad IP (%)", fontsize=7.5)
    ax2.legend(fontsize=6.8, loc="upper left")
    ax2.grid(True, linestyle=":", alpha=0.55)
    ax2.tick_params(labelsize=7)

    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=240)
    plt.close(fig)
    return buf.getvalue()


def _plot_proctor_cbr_shear_png(sample: dict[str, Any], res: dict[str, Any]) -> bytes:
    pr = res["proctor"]
    ds = res["direct_shear"]
    tx = res["triaxial"]
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(9.6, 2.95), dpi=240)

    if pr["curve"]:
        ax1.plot([c["w_pct"] for c in pr["curve"]], [c["gamma_d_kn_m3"] for c in pr["curve"]], color="#0d4f43", linewidth=1.8, label="Proctor")
        ax1.plot([c["w_pct"] for c in pr["zav_curve"]], [c["gamma_d_kn_m3"] for c in pr["zav_curve"]], linestyle="--", color="#0284c7", linewidth=1.1, label="ZAV")
        ax1.scatter([p["w_pct"] for p in pr["points"]], [p["gamma_d_kn_m3"] for p in pr["points"]], color="#b91c1c", s=22, zorder=4)
    ax1.set_title(f"Proctor · w_opt={pr['w_opt_pct']}% · γd={pr['gamma_d_max_kn_m3']}", fontsize=7.8, fontweight="bold")
    ax1.set_xlabel("w (%)", fontsize=7)
    ax1.set_ylabel("γd (kN/m³)", fontsize=7)
    ax1.legend(fontsize=6.2)
    ax1.grid(True, linestyle=":", alpha=0.5)
    ax1.tick_params(labelsize=6.5)

    if ds["points"]:
        ax2.scatter([p["sigma_n_kpa"] for p in ds["points"]], [p["tau_peak_kpa"] for p in ds["points"]], color="#b91c1c", s=24, zorder=4)
        ax2.plot([e["sigma_n_kpa"] for e in ds["envelope"]], [e["tau_kpa"] for e in ds["envelope"]], color="#145388", linewidth=1.8)
    ax2.set_title(f"Corte Directo · c'={ds['c_kpa']} kPa · φ'={ds['phi_deg']}°", fontsize=7.8, fontweight="bold")
    ax2.set_xlabel("σ'n (kPa)", fontsize=7)
    ax2.set_ylabel("τ pico (kPa)", fontsize=7)
    ax2.grid(True, linestyle=":", alpha=0.5)
    ax2.tick_params(labelsize=6.5)

    # Círculos de Mohr Triaxial
    theta = np.linspace(0, np.pi, 90)
    max_s = 100.0
    for idx_c, c in enumerate(tx.get("circles") or []):
        r_c = float(c["radius_kpa"])
        xc = float(c["center_kpa"])
        max_s = max(max_s, xc + r_c)
        ax3.plot(xc + r_c * np.cos(theta), r_c * np.sin(theta), linewidth=1.4, color=["#145388", "#0d4f43", "#b45309"][idx_c % 3])
    xs_env = np.linspace(0, max_s * 1.05, 20)
    ax3.plot(xs_env, float(tx["c_eff_kpa"]) + xs_env * np.tan(np.radians(float(tx["phi_eff_deg"]))), color="#b91c1c", linestyle="--", linewidth=1.4)
    ax3.set_title(f"Triaxial {tx['test_type']} · c'={tx['c_eff_kpa']} · φ'={tx['phi_eff_deg']}°", fontsize=7.8, fontweight="bold")
    ax3.set_xlabel("σ' (kPa)", fontsize=7)
    ax3.set_ylabel("τ (kPa)", fontsize=7)
    ax3.set_ylim(bottom=0)
    ax3.grid(True, linestyle=":", alpha=0.5)
    ax3.tick_params(labelsize=6.5)

    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=240)
    plt.close(fig)
    return buf.getvalue()


def _plot_consolidation_png(res: dict[str, Any]) -> bytes:
    con = res["consolidation"]
    fig, ax = plt.subplots(figsize=(6.4, 2.7), dpi=240)
    if con["loads"]:
        ax.semilogx([p["sigma_kpa"] for p in con["loads"]], [p["e"] for p in con["loads"]], marker="o", markersize=4.5, color="#9a3412", linewidth=1.8, label="Rama de Carga")
    if con["unloads"]:
        ax.semilogx([p["sigma_kpa"] for p in con["unloads"]], [p["e"] for p in con["unloads"]], marker="s", markersize=4, linestyle="--", color="#64748b", linewidth=1.3, label="Descarga")
    if con["sigma_p_kpa"] > 0:
        ax.axvline(con["sigma_p_kpa"], color="#b91c1c", linestyle=":", linewidth=1.3, label=f"σ'p = {con['sigma_p_kpa']} kPa")
    ax.set_title(f"Consolidación 1D (INV E-151-22) · Cc={con['cc']} · Cr={con['cr']} · OCR={con['ocr']}", fontsize=8.2, fontweight="bold")
    ax.set_xlabel("Esfuerzo Efectivo Vertical σ'v (kPa)", fontsize=7.5)
    ax.set_ylabel("Relación de Vacíos e", fontsize=7.5)
    ax.set_xticks([12.5, 25, 50, 100, 200, 400, 800])
    ax.get_xaxis().set_major_formatter(mticker.FormatStrFormatter("%g"))
    ax.get_xaxis().set_minor_formatter(mticker.NullFormatter())
    ax.legend(fontsize=6.8)
    ax.grid(True, which="both", linestyle=":", alpha=0.5)
    ax.tick_params(labelsize=7)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=240)
    plt.close(fig)
    return buf.getvalue()


def _plot_4panel_summary_png(sample: dict[str, Any], res: dict[str, Any]) -> bytes:
    cl = res["classification"]
    pr = res["proctor"]
    ds = res["direct_shear"]
    con = res["consolidation"]

    fig, axes = plt.subplots(2, 2, figsize=(9.0, 5.8), dpi=240)
    ax = axes[0, 0]
    svs = sorted([s for s in (sample.get("sieves") or []) if float(s.get("mm") or 0) > 0], key=lambda x: float(x["mm"]))
    if svs:
        ax.semilogx([float(s["mm"]) for s in svs], [float(s["pct_pass"]) for s in svs], marker="o", color="#145388", linewidth=1.9)
        ax.invert_xaxis()
    ax.set_title(f"Granulometría · {cl['uscs']} / {cl['aashto']}", fontsize=8.5, fontweight="bold")
    ax.set_xlabel("Diámetro (mm)", fontsize=7.5)
    ax.set_ylabel("% Pasa", fontsize=7.5)
    ax.set_ylim(0, 105)
    ax.grid(True, which="both", linestyle=":", alpha=0.5)

    ax = axes[0, 1]
    if pr["curve"]:
        ax.plot([c["w_pct"] for c in pr["curve"]], [c["gamma_d_kn_m3"] for c in pr["curve"]], color="#0d4f43", linewidth=1.9, label="Ajuste Proctor")
        ax.plot([c["w_pct"] for c in pr["zav_curve"]], [c["gamma_d_kn_m3"] for c in pr["zav_curve"]], linestyle="--", color="#0284c7", linewidth=1.2, label="ZAV (Sr=100%)")
        ax.scatter([p["w_pct"] for p in pr["points"]], [p["gamma_d_kn_m3"] for p in pr["points"]], color="#b91c1c", s=22, zorder=4)
    ax.set_title(f"Proctor · w_opt={pr['w_opt_pct']}% · γd_max={pr['gamma_d_max_kn_m3']}", fontsize=8.5, fontweight="bold")
    ax.set_xlabel("Humedad w (%)", fontsize=7.5)
    ax.set_ylabel("γd (kN/m³)", fontsize=7.5)
    ax.legend(fontsize=6.8)
    ax.grid(True, linestyle=":", alpha=0.5)

    ax = axes[1, 0]
    if ds["points"]:
        ax.scatter([p["sigma_n_kpa"] for p in ds["points"]], [p["tau_peak_kpa"] for p in ds["points"]], color="#b91c1c", s=26)
        ax.plot([e["sigma_n_kpa"] for e in ds["envelope"]], [e["tau_kpa"] for e in ds["envelope"]], color="#145388", linewidth=1.9)
    ax.set_title(f"Mohr-Coulomb · c'={ds['c_kpa']} kPa · φ'={ds['phi_deg']}° (R²={ds['r2']})", fontsize=8.5, fontweight="bold")
    ax.set_xlabel("σ'n (kPa)", fontsize=7.5)
    ax.set_ylabel("τ pico (kPa)", fontsize=7.5)
    ax.grid(True, linestyle=":", alpha=0.5)

    ax = axes[1, 1]
    if con["loads"]:
        ax.semilogx([p["sigma_kpa"] for p in con["loads"]], [p["e"] for p in con["loads"]], marker="o", color="#9a3412", linewidth=1.9, label="Carga")
    if con["unloads"]:
        ax.semilogx([p["sigma_kpa"] for p in con["unloads"]], [p["e"] for p in con["unloads"]], marker="s", linestyle="--", color="#64748b", linewidth=1.3, label="Descarga")
    if con["sigma_p_kpa"] > 0:
        ax.axvline(con["sigma_p_kpa"], color="#b91c1c", linestyle=":", linewidth=1.2, label=f"σ'p={con['sigma_p_kpa']} kPa")
    ax.set_title(f"Consolidación 1D · Cc={con['cc']} · OCR={con['ocr']}", fontsize=8.5, fontweight="bold")
    ax.set_xlabel("σ'v (kPa)", fontsize=7.5)
    ax.set_ylabel("Relación de vacíos e", fontsize=7.5)
    ax.set_xticks([12.5, 25, 50, 100, 200, 400, 800])
    ax.get_xaxis().set_major_formatter(mticker.FormatStrFormatter("%g"))
    ax.get_xaxis().set_minor_formatter(mticker.NullFormatter())
    ax.legend(fontsize=6.8)
    ax.grid(True, which="both", linestyle=":", alpha=0.5)

    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=240)
    plt.close(fig)
    return buf.getvalue()


# ==============================================================================
# BLOQUES REUTILIZABLES PARA PDF CORPORATIVO
# ==============================================================================

def _draw_iso_header(
    pdf: FPDF,
    cfg: dict[str, Any],
    sample: dict[str, Any],
    sheet_title: str,
    format_code: str,
    page_num: int,
    total_pages: int,
    accent_rgb: tuple[int, int, int] = (20, 52, 82),
) -> float:
    m = 10.0
    pw = 215.9 - 2 * m  # 195.9 mm
    y = m
    pdf.set_draw_color(30, 41, 59)
    pdf.set_line_width(0.25)

    # Franja superior: Logo Lab | Título + Norma | Logo Cliente / Control
    h_top = 18.0
    w_l, w_r = 40.0, 42.0
    w_c = pw - w_l - w_r
    pdf.rect(m, y, w_l, h_top)
    if not place_pdf_image_fit(pdf, cfg.get("logo_lab_b64"), m + 2, y + 1.5, w_l - 4, h_top - 3):
        pdf.set_xy(m + 1.5, y + 4.5)
        pdf.set_font("Helvetica", "B", 7.6)
        pdf.set_text_color(*accent_rgb)
        pdf.multi_cell(w_l - 3, 3.4, _pdf_safe(cfg.get("lab_name", "BENCHLINE GEOLAB")[:38]), align="C")

    pdf.set_fill_color(*accent_rgb)
    pdf.rect(m + w_l, y, w_c, 7.5, style="FD")
    pdf.set_xy(m + w_l + 1, y + 1.4)
    pdf.set_font("Helvetica", "B", 8.6)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(w_c - 2, 4.8, _pdf_safe(sheet_title), align="C")

    pdf.rect(m + w_l, y + 7.5, w_c, h_top - 7.5)
    pdf.set_text_color(30, 41, 59)
    pdf.set_xy(m + w_l + 1, y + 8.4)
    pdf.set_font("Helvetica", "B", 7.2)
    pdf.cell(w_c - 2, 3.8, _pdf_safe(cfg.get("lab_name", "")), align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
    pdf.set_x(m + w_l + 1)
    pdf.set_font("Helvetica", "I", 6.5)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(w_c - 2, 3.6, _pdf_safe(cfg.get("lab_accreditation", "")), align="C")

    xr = m + w_l + w_c
    pdf.rect(xr, y, w_r, h_top)
    has_cl = place_pdf_image_fit(pdf, cfg.get("logo_client_b64"), xr + 2, y + 1.0, w_r - 4, 7.5)
    pdf.set_text_color(17, 24, 39)
    pdf.set_xy(xr + 1.5, y + (8.8 if has_cl else 2.2))
    pdf.set_font("Helvetica", "B", 6.6)
    pdf.cell(w_r - 3, 3.2, _pdf_safe(format_code), align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
    pdf.set_x(xr + 1.5)
    pdf.set_font("Helvetica", "", 6.3)
    pdf.cell(w_r - 3, 3.0, _pdf_safe(cfg.get("format_rev", "Rev. 02")), align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
    pdf.set_x(xr + 1.5)
    pdf.set_font("Helvetica", "B", 6.5)
    pdf.cell(w_r - 3, 3.0, f"Pag. {page_num} de {total_pages}", align="C")

    y += h_top
    # Bloque de Metadatos 2 columnas
    pdf.set_fill_color(241, 245, 249)
    prof_str = (
        f"{sample.get('depth_from_m')} - {sample.get('depth_to_m')} m"
        if sample.get("depth_from_m") is not None and sample.get("depth_to_m") is not None
        else f"{sample.get('depth_m', 0)} m"
    )
    meta = [
        ("INFORME No.:", cfg.get("report_number", "INF-LAB-001"), "MUESTRA / COD. LAB:", f"{sample.get('lab_sample_code', 'LAB-01')} | {sample.get('name', '')[:26]}"),
        ("PROYECTO:", sample.get("project_name") or "", "SONDEO / PROF.:", f"{sample.get('borehole', '-')} | Prof: {prof_str} | {sample.get('abscissa', '')}"),
        ("CLIENTE / SOLICITA:", f"{sample.get('client') or cfg.get('client_name', '')}", "FECHAS REC. / EM.:", f"Rec: {cfg.get('date_received', '-')} | Em: {cfg.get('date_issued', '-')}"),
        ("MATERIAL:", sample.get("material_desc") or sample.get("name", ""), "COND. AMBIENTALES:", f"T = {cfg.get('ambient_temp_c', '21 C')} | HR = {cfg.get('ambient_rh_pct', '54%')}"),
    ]
    for l1, v1, l2, v2 in meta:
        pdf.set_xy(m, y)
        pdf.set_font("Helvetica", "B", 6.4)
        pdf.cell(26, 4.5, _pdf_safe(l1), border=1, fill=True)
        pdf.set_font("Helvetica", "", 6.6)
        pdf.cell(72, 4.5, _pdf_safe(str(v1)[:46]), border=1)
        pdf.set_font("Helvetica", "B", 6.4)
        pdf.cell(28, 4.5, _pdf_safe(l2), border=1, fill=True)
        pdf.set_font("Helvetica", "", 6.6)
        pdf.cell(pw - 126, 4.5, _pdf_safe(str(v2)[:44]), border=1)
        y += 4.5

    return y + 2.5


def _draw_iso_footer(pdf: FPDF, cfg: dict[str, Any]) -> None:
    m = 10.0
    pw = 215.9 - 2 * m
    pdf.set_xy(m, 279.4 - 9.0)
    pdf.set_font("Helvetica", "I", 6.0)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(
        pw,
        3.5,
        _pdf_safe(f"{cfg.get('lab_name', '')} | {cfg.get('lab_address', '')} | {cfg.get('lab_contact', '')} | Informe emitido por Benchline GeoLab v1.3.0"),
        align="C",
    )
    pdf.set_text_color(17, 24, 39)


def _draw_signatures_strip(pdf: FPDF, cfg: dict[str, Any], y: float, four_col: bool = True) -> float:
    m = 10.0
    pw = 215.9 - 2 * m
    roles = [
        ("EJECUTO / LABORATORISTA", cfg.get("operator_name", "-"), cfg.get("sig_operator_b64")),
        ("REVISO / COORD. TECNICA", cfg.get("tech_reviewer_name", "-"), cfg.get("sig_reviewer_b64")),
        ("REVISO / CALIDAD", cfg.get("qa_reviewer_name", "-"), None),
        ("APROBO / DIRECTOR LAB.", cfg.get("director_name", "-"), cfg.get("sig_director_b64")),
    ] if four_col else [
        ("EJECUTO / LABORATORISTA", cfg.get("operator_name", "-"), cfg.get("sig_operator_b64")),
        ("REVISO / COORD. TECNICA", cfg.get("tech_reviewer_name", "-"), cfg.get("sig_reviewer_b64")),
        ("APROBO / DIRECTOR LAB.", cfg.get("director_name", "-"), cfg.get("sig_director_b64")),
    ]
    sw = pw / len(roles)
    h_box = 22.0
    for idx, (lbl, nm, sg) in enumerate(roles):
        sx = m + idx * sw
        pdf.rect(sx, y, sw, h_box)
        pdf.set_fill_color(241, 245, 249)
        pdf.set_xy(sx, y)
        pdf.set_font("Helvetica", "B", 6.1)
        pdf.cell(sw, 4.2, _pdf_safe(lbl), border=1, align="C", fill=True)
        place_pdf_image_fit(pdf, sg, sx + 4, y + 4.8, sw - 8, 10.5)
        pdf.line(sx + 4, y + 16.2, sx + sw - 4, y + 16.2)
        pdf.set_xy(sx + 1, y + 16.8)
        pdf.set_font("Helvetica", "", 5.6)
        pdf.cell(sw - 2, 3.8, _pdf_safe(str(nm)[:38]), align="C")
    return y + h_box + 2.0


def _draw_photo_strip(pdf: FPDF, sample: dict[str, Any], y: float, h_box: float = 40.0) -> float:
    m = 10.0
    pw = 215.9 - 2 * m
    pdf.set_fill_color(20, 52, 82)
    pdf.set_text_color(255, 255, 255)
    pdf.set_xy(m, y)
    pdf.set_font("Helvetica", "B", 7.4)
    pdf.cell(pw, 5.0, "REGISTRO FOTOGRAFICO DE MUESTRAS Y PROBETAS", border=1, fill=True)
    pdf.set_text_color(17, 24, 39)
    y += 5.0

    photos = [p for p in (sample.get("photos") or []) if decode_data_uri_image(p.get("data_uri"))][:3]
    if not photos:
        pdf.rect(m, y, pw, 16.0)
        pdf.set_xy(m, y + 5.5)
        pdf.set_font("Helvetica", "I", 7.0)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(pw, 4.5, "Sin fotografias adjuntas en el registro de la muestra.", align="C")
        pdf.set_text_color(17, 24, 39)
        return y + 18.0

    slot_w = pw / len(photos)
    for idx, ph in enumerate(photos):
        px = m + idx * slot_w
        pdf.rect(px, y, slot_w, h_box)
        place_pdf_image_fit(pdf, ph.get("data_uri"), px + 2, y + 1.5, slot_w - 4, h_box - 9.5)
        pdf.set_xy(px + 1, y + h_box - 7.8)
        pdf.set_font("Helvetica", "B", 6.0)
        pdf.cell(slot_w - 2, 3.4, _pdf_safe(f"{ph.get('category', '')}: {str(ph.get('title', ''))[:42]}"), align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
        pdf.set_x(px + 1)
        pdf.set_font("Helvetica", "", 5.6)
        pdf.cell(slot_w - 2, 3.2, _pdf_safe(str(ph.get("caption", ""))[:68]), align="C")
    return y + h_box + 2.5


# ==============================================================================
# ESTILO 1: INFORME CORPORATIVO ACREDITADO ISO/IEC 17025
# ==============================================================================

def _build_iso17025_pdf(sample: dict[str, Any], res: dict[str, Any], cfg: dict[str, Any]) -> bytes:
    cl = res["classification"]
    att = cl["atterberg"]
    pr = res["proctor"]
    cbr = res["cbr"]
    ds = res["direct_shear"]
    tx = res["triaxial"]
    con = res["consolidation"]

    include_cover = bool(cfg.get("include_cover_letter", True))
    total_pages = 4 if include_cover else 3
    p_cur = 1

    pdf = FPDF(orientation="P", unit="mm", format="Letter")
    pdf.set_auto_page_break(auto=False)
    m = 10.0
    pw = 215.9 - 2 * m

    # PÁGINA 1 (OPCIONAL): CARTA DE ENTREGA DE RESULTADOS
    if include_cover:
        pdf.add_page()
        y = m
        pdf.rect(m, y, 48, 18)
        if not place_pdf_image_fit(pdf, cfg.get("logo_lab_b64"), m + 2, y + 2, 44, 14):
            pdf.set_xy(m + 2, y + 5)
            pdf.set_font("Helvetica", "B", 8.5)
            pdf.set_text_color(20, 52, 82)
            pdf.multi_cell(44, 3.8, _pdf_safe(cfg.get("lab_name", "BENCHLINE GEOLAB")[:36]), align="C")
        pdf.set_xy(m + 52, y + 2)
        pdf.set_font("Helvetica", "B", 11.5)
        pdf.set_text_color(20, 52, 82)
        pdf.cell(pw - 98, 6.0, "INFORME DE RESULTADOS DE LABORATORIO", new_x=XPos.LEFT, new_y=YPos.NEXT)
        pdf.set_x(m + 52)
        pdf.set_font("Helvetica", "", 7.8)
        pdf.set_text_color(71, 85, 105)
        pdf.cell(pw - 98, 4.5, _pdf_safe(cfg.get("lab_accreditation", "")), new_x=XPos.LEFT, new_y=YPos.NEXT)
        pdf.set_x(m + 52)
        pdf.cell(pw - 98, 4.2, _pdf_safe(f"Informe No.: {cfg.get('report_number', '')}  |  Emision: {cfg.get('date_issued', '')}"))
        pdf.rect(m + pw - 42, y, 42, 18)
        place_pdf_image_fit(pdf, cfg.get("logo_client_b64"), m + pw - 40, y + 2, 38, 14)

        y = 38.0
        pdf.set_text_color(17, 24, 39)
        pdf.set_xy(m, y)
        pdf.set_font("Helvetica", "", 9.0)
        pdf.cell(pw, 5.5, _pdf_safe(f"{cfg.get('lab_address', 'Bogota D.C.')}, {cfg.get('date_issued', '')}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 9.0)
        pdf.cell(pw, 5.2, _pdf_safe(f"Senores: {sample.get('client') or cfg.get('client_name', 'Cliente')}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 8.5)
        pdf.cell(pw, 4.8, _pdf_safe(f"Atencion: {cfg.get('requested_by', 'Ingeniero Responsable')}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.cell(pw, 4.8, _pdf_safe(f"Referencia / Contrato: {cfg.get('contract_code', '')}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.cell(pw, 4.8, _pdf_safe(f"Proyecto: {sample.get('project_name', '')}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(4)

        pdf.set_font("Helvetica", "B", 9.2)
        pdf.cell(pw, 5.5, _pdf_safe(f"ASUNTO: ENTREGA DE RESULTADOS DE ENSAYOS DE LABORATORIO — {sample.get('name', '')}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(2)
        pdf.set_font("Helvetica", "", 8.6)
        pdf.multi_cell(
            pw,
            4.8,
            _pdf_safe(
                f"Adjunto remitimos los resultados correspondientes a los ensayos de caracterizacion, compactacion, "
                f"resistencia al corte y compresibilidad ejecutados sobre la muestra {sample.get('name', '')} "
                f"(Codigo Laboratorio: {sample.get('lab_sample_code', 'LAB-01')}, Sondeo/Origen: {sample.get('borehole', '-')}, "
                f"Profundidad: {sample.get('depth_m', 0)} m). Todos los procedimientos fueron desarrollados bajo "
                f"especificaciones INVIAS 2022 (INV E-22) y normas ASTM vigentes con equipos calibrados."
            ),
        )
        pdf.ln(4)

        # Tabla resumen ejecutiva en carta de entrega
        pdf.set_fill_color(20, 52, 82)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 7.6)
        for txt, wc in [("Item", 12), ("Ensayo de Laboratorio", 58), ("Norma Vigente", 42), ("Resultado Principal", pw - 112)]:
            pdf.cell(wc, 6.0, txt, border=1, align="C", fill=True)
        pdf.ln()
        pdf.set_text_color(17, 24, 39)
        pdf.set_font("Helvetica", "", 7.6)
        ph = res.get("phases") or {}
        ucs = res.get("ucs") or {}
        ucs_str = (
            f"qu = {ucs['qu_kpa']} kPa | Su = {ucs['su_kpa']} kPa | E50 = {ucs['e50_mpa']} MPa ({ucs['consistency']})"
            if ucs.get("has_data")
            else "No aplica / Suelo granular"
        )
        cover_rows = [
            ("1", "Humedad, Gs y Relaciones de Fases", "INV E-122/128/733-22", f"wn={sample.get('wn_pct','-')}% | Gs={sample.get('gs',2.67)} | gd={ph.get('gamma_d_kn_m3','-')} kN/m3 | e0={ph.get('void_ratio_e','-')} | Sr={ph.get('saturation_sr_pct','-')}%"),
            ("2", "Granulometria y Lavado Tamiz #200", "INV E-123/214-22 · D6913", f"Grava {cl['gravel_pct']}% | Arena {cl['sand_pct']}% | Finos {cl['fines_pct']}%"),
            ("3", "Limites de Atterberg (LL, LP, IP)", "INV E-125/126-22 · D4318", f"LL = {att['ll_pct']}% | LP = {att['pl_pct']}% | IP = {att['pi_pct']}% | IL = {att['liquidity_index']}"),
            ("4", "Clasificacion USCS / AASHTO", "ASTM D2487 · M 145", f"{cl['uscs']} ({cl['uscs_name'][:28]}) | {cl['aashto']}"),
            ("5", "Compactacion Proctor (w_opt / gamma_d)", "INV E-141/142-22 · D1557", f"w_opt = {pr['w_opt_pct']}%  |  gamma_d_max = {pr['gamma_d_max_kn_m3']} kN/m3"),
            ("6", "Relacion de Soporte CBR y Modulo Mr", "INV E-148-22 · D1883-21", f"CBR 95% = {cbr['cbr_95_pct']}% | CBR 98% = {cbr['cbr_98_pct']}% | Mr = {cbr['mr_95_mpa']} MPa"),
            ("7", "Compresion Inconfinada (qu / Su / E50)", "INV E-152-22 · D2166-16", ucs_str),
            ("8", "Corte Directo (Mohr-Coulomb)", "INV E-154-22 · D3080-11", f"c' = {ds['c_kpa']} kPa  |  phi' = {ds['phi_deg']} deg  (R2 = {ds['r2']})"),
            ("9", f"Compresion Triaxial ({tx['test_type']})", "INV E-153-22 · D4767-20", f"c' = {tx['c_eff_kpa']} kPa  |  phi' = {tx['phi_eff_deg']} deg"),
            ("10", "Consolidacion Unidimensional 1D", "INV E-151-22 · D2435-20", f"Cc = {con['cc']} | Cr = {con['cr']} | sigma'p = {con['sigma_p_kpa']} kPa | OCR = {con['ocr']}"),
        ]
        for idx_r, (it, ens, nrm, val) in enumerate(cover_rows):
            fill = idx_r % 2 == 1
            pdf.set_fill_color(248, 250, 252) if fill else pdf.set_fill_color(255, 255, 255)
            pdf.cell(12, 5.4, it, border=1, align="C", fill=fill)
            pdf.cell(58, 5.4, _pdf_safe(ens), border=1, fill=fill)
            pdf.cell(42, 5.4, _pdf_safe(nrm), border=1, align="C", fill=fill)
            pdf.cell(pw - 112, 5.4, _pdf_safe(val), border=1, fill=fill, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        # Equipos empleados
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 7.8)
        pdf.set_fill_color(236, 241, 247)
        pdf.cell(pw, 5.5, "EQUIPOS PRINCIPALES UTILIZADOS (CON CALIBRACION VIGENTE)", border=1, fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 7.3)
        eq_pairs = [
            ("Balanza:", cfg.get("equipment_balance", "-"), "Horno:", cfg.get("equipment_oven", "-")),
            ("Tamices:", cfg.get("equipment_sieves", "-"), "Prensa / Carga:", cfg.get("equipment_press", "-")),
        ]
        for l1, v1, l2, v2 in eq_pairs:
            pdf.cell(22, 5.0, l1, border=1)
            pdf.cell(76, 5.0, _pdf_safe(v1), border=1)
            pdf.cell(24, 5.0, l2, border=1)
            pdf.cell(pw - 122, 5.0, _pdf_safe(v2), border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        _draw_signatures_strip(pdf, cfg, 240.0, four_col=True)
        _draw_iso_footer(pdf, cfg)
        p_cur += 1

    # PÁGINA 2: CLASIFICACIÓN, GRANULOMETRÍA Y LÍMITES DE ATTERBERG
    pdf.add_page()
    y = _draw_iso_header(pdf, cfg, sample, "CLASIFICACION DE SUELOS, GRANULOMETRIA Y ATTERBERG", cfg.get("format_code", "LAB-PO10-FOR71"), p_cur, total_pages)
    p_cur += 1

    # Gráficas Granulometría + Casagrande
    g_att_png = _plot_grad_and_atterberg_png(sample, res)
    pdf.image(io.BytesIO(g_att_png), x=m, y=y, w=pw)
    y += 70.0

    # Tablas lado a lado: Granulometría (izq 98mm) | Límites Atterberg (der 94mm)
    pdf.set_xy(m, y)
    pdf.set_fill_color(20, 52, 82)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 7.2)
    pdf.cell(98, 5.2, "1. ANALISIS GRANULOMETRICO (INV E-123/214-22)", border=1, fill=True, align="C")
    pdf.set_xy(m + 101, y)
    pdf.cell(pw - 101, 5.2, "2. LIMITES DE CONSISTENCIA (INV E-125/126-22)", border=1, fill=True, align="C")
    pdf.set_text_color(17, 24, 39)

    yt = y + 5.2
    pdf.set_xy(m, yt)
    pdf.set_fill_color(236, 241, 247)
    pdf.set_font("Helvetica", "B", 6.8)
    for t, w_c in [("Tamiz", 26), ("Abertura (mm)", 26), ("% Pasa", 23), ("% Retenido", 23)]:
        pdf.cell(w_c, 4.8, t, border=1, align="C", fill=True)
    y_l = yt + 4.8
    pdf.set_font("Helvetica", "", 6.8)
    for sv in (sample.get("sieves") or [])[:10]:
        pp = float(sv.get("pct_pass", 0))
        pdf.set_xy(m, y_l)
        pdf.cell(26, 4.5, _pdf_safe(sv.get("label", "")), border=1, align="C")
        pdf.cell(26, 4.5, f"{float(sv.get('mm', 0)):.3f}", border=1, align="R")
        pdf.cell(23, 4.5, f"{pp:.1f}", border=1, align="R")
        pdf.cell(23, 4.5, f"{max(0.0, 100.0 - pp):.1f}", border=1, align="R")
        y_l += 4.5

    # Tabla derecha: Atterberg
    pdf.set_xy(m + 101, yt)
    pdf.set_font("Helvetica", "B", 6.8)
    w_r_tbl = pw - 101
    pdf.cell(w_r_tbl * 0.5, 4.8, "Golpes N (Copa Casagrande)", border=1, align="C", fill=True)
    pdf.cell(w_r_tbl * 0.5, 4.8, "Contenido de Humedad w (%)", border=1, align="C", fill=True)
    y_r = yt + 4.8
    pdf.set_font("Helvetica", "", 6.8)
    for pt in (sample.get("ll_points") or [])[:5]:
        pdf.set_xy(m + 101, y_r)
        pdf.cell(w_r_tbl * 0.5, 4.5, str(pt.get("blows", "")), border=1, align="C")
        pdf.cell(w_r_tbl * 0.5, 4.5, f"{float(pt.get('w_pct', 0)):.1f}%", border=1, align="R")
        y_r += 4.5
    pdf.set_xy(m + 101, y_r + 1.5)
    pdf.set_font("Helvetica", "B", 6.8)
    pdf.cell(w_r_tbl, 4.6, _pdf_safe(f"Lecturas LP (%): {', '.join(str(v) for v in (sample.get('pl_values') or []))}"), border=1, fill=True)
    y_r += 6.1
    for lbl, val in [
        ("Limite Liquido LL (N = 25):", f"{att['ll_pct']} %"),
        ("Limite Plastico LP:", f"{att['pl_pct']} %"),
        ("Indice de Plasticidad IP:", f"{att['pi_pct']} %"),
        ("Indice de Liquidez IL:", f"{att['liquidity_index']}"),
    ]:
        pdf.set_xy(m + 101, y_r)
        pdf.set_font("Helvetica", "B", 6.8)
        pdf.cell(w_r_tbl * 0.58, 4.6, lbl, border=1)
        pdf.set_font("Helvetica", "", 6.8)
        pdf.cell(w_r_tbl * 0.42, 4.6, val, border=1, align="R")
        y_r += 4.6

    # Franja 4-box de Clasificación y Resumen (estilo INGETEC FOR-71)
    y_sum = max(y_l, y_r) + 5.0
    bw = pw / 4.0
    boxes = [
        ("COMPOSICION (%)", f"Grava: {cl['gravel_pct']}%\nArena: {cl['sand_pct']}%\nFinos (#200): {cl['fines_pct']}%"),
        ("DIAMETROS Y GRADACION", f"D60 = {cl.get('d60_mm') or '-'} mm\nD30 = {cl.get('d30_mm') or '-'} mm\nCu = {cl.get('cu') or '-'} | Cc = {cl.get('cc') or '-'}"),
        ("CLASIFICACION USCS", f"Simbolo: {cl['uscs']}\n{cl['uscs_name'][:34]}\nNorma: ASTM D2487-17e1"),
        ("AASHTO Y ESTADO", f"Grupo: {cl['aashto']}\nwn = {sample.get('wn_pct', '-')}% | Gs = {sample.get('gs', 2.67)}\n{cl['subgrade_rating'][:30]}"),
    ]
    for idx_b, (bt, bc) in enumerate(boxes):
        bx = m + idx_b * bw
        pdf.rect(bx, y_sum, bw, 22.0)
        pdf.set_fill_color(236, 241, 247)
        pdf.set_xy(bx, y_sum)
        pdf.set_font("Helvetica", "B", 6.5)
        pdf.cell(bw, 4.8, bt, border=1, align="C", fill=True)
        pdf.set_xy(bx + 1.5, y_sum + 5.8)
        pdf.set_font("Helvetica", "", 6.7)
        pdf.multi_cell(bw - 3, 4.4, _pdf_safe(bc), align="C")

    _draw_signatures_strip(pdf, cfg, 244.0, four_col=True)
    _draw_iso_footer(pdf, cfg)

    # PÁGINA 3: COMPACTACIÓN PROCTOR, CBR, CORTE DIRECTO Y TRIAXIAL
    pdf.add_page()
    y = _draw_iso_header(pdf, cfg, sample, "COMPACTACION PROCTOR, CBR Y RESISTENCIA AL CORTE", "LAB-PO10-FOR48", p_cur, total_pages)
    p_cur += 1

    pcs_png = _plot_proctor_cbr_shear_png(sample, res)
    pdf.image(io.BytesIO(pcs_png), x=m, y=y, w=pw)
    y += 63.0

    # Tabla Proctor + CBR
    pdf.set_xy(m, y)
    pdf.set_fill_color(20, 52, 82)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 7.2)
    pdf.cell(94, 5.0, _pdf_safe(f"3. COMPACTACION PROCTOR - {pr['method']}"), border=1, fill=True, align="C")
    pdf.set_xy(m + 97, y)
    pdf.cell(pw - 97, 5.0, "4. RELACION DE SOPORTE CBR (INV E-148-22)", border=1, fill=True, align="C")
    pdf.set_text_color(17, 24, 39)

    yt = y + 5.0
    pdf.set_fill_color(236, 241, 247)
    pdf.set_font("Helvetica", "B", 6.6)
    pdf.set_xy(m, yt)
    for t, w_c in [("w (%)", 22), ("gamma_d (kN/m3)", 26), ("rho_d (g/cm3)", 24), ("gamma_h (kN/m3)", 22)]:
        pdf.cell(w_c, 4.6, t, border=1, align="C", fill=True)
    y_l = yt + 4.6
    pdf.set_font("Helvetica", "", 6.7)
    for pt in pr["points"][:6]:
        gd = float(pt["gamma_d_kn_m3"])
        w = float(pt["w_pct"])
        pdf.set_xy(m, y_l)
        pdf.cell(22, 4.4, f"{w:.1f}", border=1, align="R")
        pdf.cell(26, 4.4, f"{gd:.2f}", border=1, align="R")
        pdf.cell(24, 4.4, f"{gd / 9.81:.3f}", border=1, align="R")
        pdf.cell(22, 4.4, f"{gd * (1 + w / 100.0):.2f}", border=1, align="R")
        y_l += 4.4
    pdf.set_xy(m, y_l)
    pdf.set_font("Helvetica", "B", 6.7)
    pdf.cell(94, 4.8, _pdf_safe(f"w_opt = {pr['w_opt_pct']}%  |  gamma_d_max = {pr['gamma_d_max_kn_m3']} kN/m3 ({pr['rho_d_max_g_cm3']} g/cm3)"), border=1, fill=True, align="C")
    y_l += 4.8

    # CBR tabla derecha
    w_cbr = pw - 97
    pdf.set_xy(m + 97, yt)
    pdf.set_font("Helvetica", "B", 6.5)
    for t, frac in [("Golpes", 0.16), ("gamma_d", 0.20), ("CBR 0.1\"", 0.21), ("CBR 0.2\"", 0.21), ("CBR (%)", 0.22)]:
        pdf.cell(w_cbr * frac, 4.6, t, border=1, align="C", fill=True)
    y_r = yt + 4.6
    pdf.set_font("Helvetica", "", 6.7)
    for sp in (cbr.get("specimens") or [])[:5]:
        pdf.set_xy(m + 97, y_r)
        pdf.cell(w_cbr * 0.16, 4.4, str(sp["blows"]), border=1, align="C")
        pdf.cell(w_cbr * 0.20, 4.4, f"{sp['gamma_d_kn_m3']:.2f}", border=1, align="R")
        pdf.cell(w_cbr * 0.21, 4.4, f"{sp['cbr_01_pct']:.1f}%", border=1, align="R")
        pdf.cell(w_cbr * 0.21, 4.4, f"{sp['cbr_02_pct']:.1f}%", border=1, align="R")
        pdf.cell(w_cbr * 0.22, 4.4, f"{sp['cbr_pct']:.1f}%", border=1, align="R")
        y_r += 4.4
    pdf.set_xy(m + 97, y_r)
    pdf.set_font("Helvetica", "B", 6.6)
    pdf.cell(w_cbr, 4.8, _pdf_safe(f"CBR 95% = {cbr['cbr_95_pct']}%  |  CBR 98% = {cbr['cbr_98_pct']}%  |  Mr = {cbr['mr_95_mpa']} MPa"), border=1, fill=True, align="C")
    y_r += 4.8

    # Tablas Corte Directo y Triaxial
    y_sh = max(y_l, y_r) + 5.0
    pdf.set_xy(m, y_sh)
    pdf.set_fill_color(20, 52, 82)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 7.2)
    pdf.cell(94, 5.0, "5. CORTE DIRECTO (INV E-154-22 / ASTM D3080)", border=1, fill=True, align="C")
    pdf.set_xy(m + 97, y_sh)
    pdf.cell(pw - 97, 5.0, _pdf_safe(f"6. TRIAXIAL {tx['test_type']} (INV E-153-22 / ASTM D4767)"), border=1, fill=True, align="C")
    pdf.set_text_color(17, 24, 39)

    yt2 = y_sh + 5.0
    pdf.set_fill_color(236, 241, 247)
    pdf.set_font("Helvetica", "B", 6.6)
    pdf.set_xy(m, yt2)
    pdf.cell(47, 4.6, "Esfuerzo Normal sigma'n (kPa)", border=1, align="C", fill=True)
    pdf.cell(47, 4.6, "Resistencia Corte tau pico (kPa)", border=1, align="C", fill=True)
    y_l2 = yt2 + 4.6
    pdf.set_font("Helvetica", "", 6.8)
    for pt in ds["points"][:5]:
        pdf.set_xy(m, y_l2)
        pdf.cell(47, 4.5, f"{pt['sigma_n_kpa']:.1f}", border=1, align="R")
        pdf.cell(47, 4.5, f"{pt['tau_peak_kpa']:.1f}", border=1, align="R")
        y_l2 += 4.5
    pdf.set_xy(m, y_l2)
    pdf.set_font("Helvetica", "B", 6.8)
    pdf.cell(94, 5.0, _pdf_safe(f"c' = {ds['c_kpa']} kPa   |   phi' = {ds['phi_deg']} deg   |   R2 = {ds['r2']}"), border=1, fill=True, align="C")

    pdf.set_xy(m + 97, yt2)
    pdf.set_font("Helvetica", "B", 6.5)
    for t, frac in [("sigma3 (kPa)", 0.33), ("Delta sigma (kPa)", 0.34), ("u falla (kPa)", 0.33)]:
        pdf.cell(w_cbr * frac, 4.6, t, border=1, align="C", fill=True)
    y_r2 = yt2 + 4.6
    pdf.set_font("Helvetica", "", 6.8)
    for st in (sample.get("triaxial_stages") or [])[:5]:
        pdf.set_xy(m + 97, y_r2)
        pdf.cell(w_cbr * 0.33, 4.5, f"{float(st['sigma3_kpa']):.1f}", border=1, align="R")
        pdf.cell(w_cbr * 0.34, 4.5, f"{float(st['deviator_kpa']):.1f}", border=1, align="R")
        pdf.cell(w_cbr * 0.33, 4.5, f"{float(st['u_failure_kpa']):.1f}", border=1, align="R")
        y_r2 += 4.5
    pdf.set_xy(m + 97, y_r2)
    pdf.set_font("Helvetica", "B", 6.8)
    pdf.cell(w_cbr, 5.0, _pdf_safe(f"c' = {tx['c_eff_kpa']} kPa   |   phi' = {tx['phi_eff_deg']} deg   |   R2 = {tx['r2']}"), border=1, fill=True, align="C")

    _draw_signatures_strip(pdf, cfg, 244.0, four_col=True)
    _draw_iso_footer(pdf, cfg)

    # PÁGINA 4: CONSOLIDACIÓN 1D, REGISTRO FOTOGRÁFICO, OBSERVACIONES Y FIRMAS
    pdf.add_page()
    y = _draw_iso_header(pdf, cfg, sample, "CONSOLIDACION 1D, REGISTRO FOTOGRAFICO Y APROBACION", "LAB-PO10-FOR51", p_cur, total_pages)

    # Consolidación: tabla izq (68 mm) + gráfica der (124 mm)
    con_png = _plot_consolidation_png(res)
    pdf.image(io.BytesIO(con_png), x=m + 71, y=y, w=pw - 71)

    pdf.set_xy(m, y)
    pdf.set_fill_color(20, 52, 82)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 7.0)
    pdf.cell(68, 5.0, "7. CONSOLIDACION 1D (INV E-151-22)", border=1, fill=True, align="C")
    pdf.set_text_color(17, 24, 39)
    yc = y + 5.0
    pdf.set_fill_color(236, 241, 247)
    pdf.set_font("Helvetica", "B", 6.6)
    pdf.set_xy(m, yc)
    pdf.cell(34, 4.5, "sigma'v (kPa)", border=1, align="C", fill=True)
    pdf.cell(34, 4.5, "Rel. Vacios e", border=1, align="C", fill=True)
    yc += 4.5
    pdf.set_font("Helvetica", "", 6.7)
    for pt in con["loads"][:8]:
        pdf.set_xy(m, yc)
        pdf.cell(34, 4.3, f"{pt['sigma_kpa']:.1f}", border=1, align="R")
        pdf.cell(34, 4.3, f"{pt['e']:.3f}", border=1, align="R")
        yc += 4.3
    pdf.set_xy(m, yc + 1.5)
    pdf.set_font("Helvetica", "B", 6.5)
    pdf.multi_cell(
        68,
        3.8,
        _pdf_safe(f"Cc = {con['cc']} | Cr = {con['cr']}\nsigma'p = {con['sigma_p_kpa']} kPa | OCR = {con['ocr']}\nEstado: {con['state']} | Cv = {con['cv_m2_yr']} m2/ano"),
        border=1,
        fill=True,
    )

    y_after_con = max(y + 56.0, yc + 15.0)
    y_after_ph = _draw_photo_strip(pdf, sample, y_after_con, h_box=46.0)

    # Observaciones
    pdf.set_xy(m, y_after_ph + 1.0)
    pdf.set_fill_color(236, 241, 247)
    pdf.set_font("Helvetica", "B", 7.2)
    pdf.cell(pw, 5.0, "OBSERVACIONES Y DECLARACION DE CONFORMIDAD", border=1, fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(m)
    pdf.set_font("Helvetica", "", 6.9)
    pdf.multi_cell(pw, 3.8, _pdf_safe(cfg.get("observations") or ""), border=1)

    _draw_signatures_strip(pdf, cfg, 244.0, four_col=True)
    _draw_iso_footer(pdf, cfg)
    return bytes(pdf.output())


# ==============================================================================
# ESTILO 2: FORMATO SGI CONSULTORÍA INVIAS / PAVIMENTOS
# ==============================================================================

def _build_sgi_invias_pdf(sample: dict[str, Any], res: dict[str, Any], cfg: dict[str, Any]) -> bytes:
    cl = res["classification"]
    att = cl["atterberg"]
    pr = res["proctor"]
    cbr = res["cbr"]
    ds = res["direct_shear"]
    tx = res["triaxial"]
    con = res["consolidation"]

    pdf = FPDF(orientation="P", unit="mm", format="Letter")
    pdf.set_auto_page_break(auto=False)
    m = 10.0
    pw = 215.9 - 2 * m

    # Página 1: Encabezado SGI + Equipos + Panel 4 gráficas + Resumen normativo INV E-22
    pdf.add_page()
    y = _draw_iso_header(
        pdf, cfg, sample,
        "SISTEMA DE GESTION INTEGRAL - INFORME DE ENSAYOS INVIAS 2022",
        f"SGI-{cfg.get('format_code', 'LAB-123')}",
        1, 2, accent_rgb=(13, 79, 67),
    )

    # Tabla de equipos (típica de formatos SGI P&G)
    pdf.set_fill_color(236, 241, 247)
    pdf.set_xy(m, y)
    pdf.set_font("Helvetica", "B", 6.6)
    pdf.cell(pw, 4.4, "EQUIPOS UTILIZADOS EN EL PROCEDIMIENTO", border=1, align="C", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 6.4)
    pdf.set_x(m)
    pdf.cell(pw * 0.5, 4.2, _pdf_safe(f"Balanza: {cfg.get('equipment_balance', '')}"), border=1)
    pdf.cell(pw * 0.5, 4.2, _pdf_safe(f"Horno: {cfg.get('equipment_oven', '')}"), border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(m)
    pdf.cell(pw * 0.5, 4.2, _pdf_safe(f"Tamices: {cfg.get('equipment_sieves', '')}"), border=1)
    pdf.cell(pw * 0.5, 4.2, _pdf_safe(f"Prensa / Carga: {cfg.get('equipment_press', '')}"), border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    y = pdf.get_y() + 2.5
    panel_png = _plot_4panel_summary_png(sample, res)
    pdf.image(io.BytesIO(panel_png), x=m, y=y, w=pw)
    y += 126.0

    # Resumen compacto INV E-22
    pdf.set_xy(m, y)
    pdf.set_fill_color(13, 79, 67)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 7.2)
    pdf.cell(pw, 5.0, "RESUMEN INTEGRAL DE PARAMETROS NORMATIVOS (INVIAS 2022 / ASTM)", border=1, fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_color(17, 24, 39)
    pdf.set_font("Helvetica", "", 7.1)
    ph = res.get("phases") or {}
    ucs = res.get("ucs") or {}
    ucs_line = f"qu={ucs['qu_kpa']} kPa | Su={ucs['su_kpa']} kPa | E50={ucs['e50_mpa']} MPa ({ucs['consistency']})" if ucs.get("has_data") else "No aplica / Granular"
    sgi_rows = [
        ("Clasificacion USCS / AASHTO (D2487 / M145)", f"{cl['uscs']} ({cl['uscs_name'][:32]})  |  {cl['aashto']}"),
        ("Fases y Granulometria (INV E-122/123/128-22)", f"wn={sample.get('wn_pct','-')}% | gd={ph.get('gamma_d_kn_m3','-')} kN/m3 | e0={ph.get('void_ratio_e','-')} | Finos {cl['fines_pct']}%"),
        ("Limites de Consistencia (INV E-125/126-22)", f"LL = {att['ll_pct']}%  |  LP = {att['pl_pct']}%  |  IP = {att['pi_pct']}%  |  IL = {att['liquidity_index']}"),
        ("Proctor y CBR (INV E-141/142/148-22)", f"w_opt = {pr['w_opt_pct']}% | yd_max = {pr['gamma_d_max_kn_m3']} kN/m3 | CBR95 = {cbr['cbr_95_pct']}% | Mr = {cbr['mr_95_mpa']} MPa"),
        ("Compresion Inconfinada (INV E-152-22 / D2166)", ucs_line),
        ("Corte Directo y Triaxial (INV E-154/153-22)", f"CD: c'={ds['c_kpa']} kPa, phi'={ds['phi_deg']} deg | TX {tx['test_type']}: c'={tx['c_eff_kpa']} kPa, phi'={tx['phi_eff_deg']} deg"),
        ("Consolidacion 1D (INV E-151-22)", f"Cc = {con['cc']}  |  Cr = {con['cr']}  |  sigma'p = {con['sigma_p_kpa']} kPa  |  OCR = {con['ocr']}"),
    ]
    for lbl, val in sgi_rows:
        pdf.set_x(m)
        pdf.set_font("Helvetica", "B", 6.8)
        pdf.cell(72, 4.4, _pdf_safe(lbl), border=1)
        pdf.set_font("Helvetica", "", 6.9)
        pdf.cell(pw - 72, 4.4, _pdf_safe(val), border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    _draw_iso_footer(pdf, cfg)

    # Página 2: Tablas detalladas + Registro Fotográfico + Firmas SGI
    pdf.add_page()
    y = _draw_iso_header(
        pdf, cfg, sample,
        "ANEXO DE CALCULOS, REGISTRO FOTOGRAFICO Y CONTROL SGI",
        f"SGI-{cfg.get('format_code', 'LAB-123')}",
        2, 2, accent_rgb=(13, 79, 67),
    )

    # Granulometría + CBR lado a lado
    pdf.set_fill_color(13, 79, 67)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 7.0)
    pdf.set_xy(m, y)
    pdf.cell(94, 5.0, "TAMIZADO GRANULOMETRICO (INV E-123-22)", border=1, fill=True, align="C")
    pdf.set_xy(m + 98, y)
    pdf.cell(pw - 98, 5.0, "ESPECIMENES CBR 3 ENERGIAS (INV E-148-22)", border=1, fill=True, align="C")
    pdf.set_text_color(17, 24, 39)
    yt = y + 5.0
    pdf.set_fill_color(236, 241, 247)
    pdf.set_font("Helvetica", "B", 6.5)
    pdf.set_xy(m, yt)
    for t, wc in [("Tamiz", 28), ("mm", 22), ("% Pasa", 22), ("% Ret.", 22)]:
        pdf.cell(wc, 4.6, t, border=1, align="C", fill=True)
    yl = yt + 4.6
    pdf.set_font("Helvetica", "", 6.7)
    for sv in (sample.get("sieves") or [])[:9]:
        pp = float(sv.get("pct_pass", 0))
        pdf.set_xy(m, yl)
        pdf.cell(28, 4.4, _pdf_safe(sv.get("label", "")), border=1, align="C")
        pdf.cell(22, 4.4, f"{float(sv.get('mm', 0)):.3f}", border=1, align="R")
        pdf.cell(22, 4.4, f"{pp:.1f}", border=1, align="R")
        pdf.cell(22, 4.4, f"{max(0.0, 100.0 - pp):.1f}", border=1, align="R")
        yl += 4.4

    wcbr = pw - 98
    pdf.set_xy(m + 98, yt)
    pdf.set_font("Helvetica", "B", 6.5)
    for t, f in [("Golpes", 0.2), ("gamma_d", 0.2), ("CBR 0.1", 0.2), ("CBR 0.2", 0.2), ("CBR %", 0.2)]:
        pdf.cell(wcbr * f, 4.6, t, border=1, align="C", fill=True)
    yr = yt + 4.6
    pdf.set_font("Helvetica", "", 6.7)
    for sp in (cbr.get("specimens") or [])[:6]:
        pdf.set_xy(m + 98, yr)
        pdf.cell(wcbr * 0.2, 4.4, str(sp["blows"]), border=1, align="C")
        pdf.cell(wcbr * 0.2, 4.4, f"{sp['gamma_d_kn_m3']:.2f}", border=1, align="R")
        pdf.cell(wcbr * 0.2, 4.4, f"{sp['cbr_01_pct']:.1f}%", border=1, align="R")
        pdf.cell(wcbr * 0.2, 4.4, f"{sp['cbr_02_pct']:.1f}%", border=1, align="R")
        pdf.cell(wcbr * 0.2, 4.4, f"{sp['cbr_pct']:.1f}%", border=1, align="R")
        yr += 4.4

    y_next = max(yl, yr) + 6.0
    y_next = _draw_photo_strip(pdf, sample, y_next, h_box=54.0)

    pdf.set_xy(m, y_next + 2.0)
    pdf.set_fill_color(236, 241, 247)
    pdf.set_font("Helvetica", "B", 7.0)
    pdf.cell(pw, 5.0, "OBSERVACIONES TECNICAS SGI", border=1, fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(m)
    pdf.set_font("Helvetica", "", 6.9)
    pdf.multi_cell(pw, 3.8, _pdf_safe(cfg.get("observations") or ""), border=1)

    _draw_signatures_strip(pdf, cfg, 244.0, four_col=False)
    _draw_iso_footer(pdf, cfg)
    return bytes(pdf.output())


# ==============================================================================
# ESTILO 3: EJECUTIVO COMPACTO BENCHLINE
# ==============================================================================

def _build_compact_pdf(sample: dict[str, Any], res: dict[str, Any], cfg: dict[str, Any]) -> bytes:
    cl = res["classification"]
    att = cl["atterberg"]
    pr = res["proctor"]
    cbr = res["cbr"]
    ds = res["direct_shear"]
    con = res["consolidation"]

    panel_png = _plot_4panel_summary_png(sample, res)
    pdf = FPDF(orientation="P", unit="mm", format="Letter")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()
    m = 10.0
    pw = 215.9 - 2 * m

    y = _draw_iso_header(pdf, cfg, sample, "BENCHLINE GEOLAB | RESUMEN EJECUTIVO DE LABORATORIO", cfg.get("format_code", "BL-GL-01"), 1, 1)
    pdf.image(io.BytesIO(panel_png), x=m, y=y, w=pw)
    y += 124.0
    pdf.set_xy(m, y)

    pdf.set_font("Helvetica", "B", 8.2)
    pdf.set_fill_color(20, 52, 82)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(pw, 5.4, "RESUMEN NORMATIVO DE RESULTADOS (INVIAS 2022 / ASTM VIGENTES)", border=1, fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_color(17, 24, 39)
    rows = [
        ("Clasificacion USCS (ASTM D2487-17e1)", f"{cl['uscs']} - {cl['uscs_name']}"),
        ("Clasificacion AASHTO M 145-91(2021)", f"{cl['aashto']} | Grava {cl['gravel_pct']}% / Arena {cl['sand_pct']}% / Finos {cl['fines_pct']}%"),
        ("Limites Atterberg (INV E-125/126-22)", f"LL = {att['ll_pct']}% | LP = {att['pl_pct']}% | IP = {att['pi_pct']}% | IL = {att['liquidity_index']}"),
        ("Compactacion Proctor (INV E-141/142-22)", f"w_opt = {pr['w_opt_pct']}% | gamma_d_max = {pr['gamma_d_max_kn_m3']} kN/m3 ({pr['rho_d_max_g_cm3']} g/cm3)"),
        ("Relacion de Soporte CBR (INV E-148-22)", f"CBR 95% = {cbr['cbr_95_pct']}% | CBR 98% = {cbr['cbr_98_pct']}% | Mr (95%) = {cbr['mr_95_mpa']} MPa"),
        ("Corte Directo Mohr-Coulomb (INV E-154-22)", f"c' = {ds['c_kpa']} kPa | phi' = {ds['phi_deg']} deg | R2 = {ds['r2']}"),
        ("Triaxial (INV E-153-22 / ASTM D4767-20)", f"Tipo {res['triaxial']['test_type']} | c' = {res['triaxial']['c_eff_kpa']} kPa | phi' = {res['triaxial']['phi_eff_deg']} deg"),
        ("Consolidacion 1D (INV E-151-22)", f"Cc = {con['cc']} | Cr = {con['cr']} | sigma'_p = {con['sigma_p_kpa']} kPa | OCR = {con['ocr']} | Cv = {con['cv_m2_yr']} m2/ano"),
    ]
    pdf.set_font("Helvetica", "", 7.5)
    for lbl, val in rows:
        pdf.set_x(m)
        pdf.cell(68, 4.9, _pdf_safe(lbl), border=1)
        pdf.cell(pw - 68, 4.9, _pdf_safe(val), border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    _draw_signatures_strip(pdf, cfg, 242.0, four_col=False)
    _draw_iso_footer(pdf, cfg)
    return bytes(pdf.output())


def build_lab_pdf(
    sample: dict[str, Any],
    res: dict[str, Any],
    report_config: dict[str, Any] | None = None,
    template: str | None = None,
) -> bytes:
    """Genera informe PDF de laboratorio según el estilo seleccionado (iso_17025, sgi_invias, benchline_compact)."""
    cfg = merge_lab_config(report_config)
    style = (template or cfg.get("template_style") or "iso_17025").strip().lower()
    if style == "sgi_invias":
        return _build_sgi_invias_pdf(sample, res, cfg)
    if style == "benchline_compact":
        return _build_compact_pdf(sample, res, cfg)
    return _build_iso17025_pdf(sample, res, cfg)


# ==============================================================================
# EXPORTACIÓN EXCEL CORPORATIVA FORMULADA (CON LOGOS, GRÁFICAS, FOTOS Y FIRMAS)
# ==============================================================================

def _xl_embed_img(ws, uri: str | None, anchor: str, max_w: int, max_h: int) -> bool:
    dec = decode_data_uri_image(uri)
    if not dec:
        return False
    raw, w, h = dec
    ratio = min(max_w / max(w, 1), max_h / max(h, 1))
    im = XLImage(io.BytesIO(raw))
    im.width, im.height = max(14, int(w * ratio)), max(14, int(h * ratio))
    ws.add_image(im, anchor)
    return True


def build_lab_xlsx(
    sample: dict[str, Any],
    res: dict[str, Any],
    report_config: dict[str, Any] | None = None,
    template: str | None = None,
) -> bytes:
    """Genera libro Excel corporativo formulado (5 hojas) con logos, gráficas 240 DPI, fotografías y firmas."""
    cfg = merge_lab_config(report_config)
    style = (template or cfg.get("template_style") or "iso_17025").strip().lower()
    accent_hex = "0D4F43" if style == "sgi_invias" else "143452"

    wb = Workbook()
    thin = Side(style="thin", color="475569")
    bdr = Border(left=thin, right=thin, top=thin, bottom=thin)
    hdr_fill = PatternFill("solid", fgColor=accent_hex)
    sub_fill = PatternFill("solid", fgColor="E2E8F0")
    zebra_fill = PatternFill("solid", fgColor="F8FAFC")
    hdr_font = Font(bold=True, color="FFFFFF", size=9.5)

    cl = res["classification"]
    att = cl["atterberg"]
    pr = res["proctor"]
    cbr = res["cbr"]
    ds = res["direct_shear"]
    tx = res["triaxial"]
    con = res["consolidation"]

    # ---- HOJA 1: Resumen_Lab (Informe Corporativo Imprimible) ----
    ws = wb.active
    ws.title = "Resumen_Lab"
    ws.merge_cells("A1:B3")
    ws.merge_cells("C1:F2")
    ws.merge_cells("C3:F3")
    ws.merge_cells("G1:H1")
    ws.merge_cells("G2:H2")
    ws.merge_cells("G3:H3")

    ws["A1"] = cfg.get("lab_name", "BENCHLINE GEOLAB")
    ws["A1"].font = Font(bold=True, size=9, color=accent_hex)
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    if _xl_embed_img(ws, cfg.get("logo_lab_b64"), "A1", 130, 52):
        ws["A1"] = ""

    style_title = {
        "iso_17025": "INFORME DE RESULTADOS DE LABORATORIO (ISO/IEC 17025)",
        "sgi_invias": "SISTEMA DE GESTIÓN INTEGRAL — INFORME ENSAYOS INVIAS 2022",
        "benchline_compact": "BENCHLINE GEOLAB — RESUMEN EJECUTIVO DE LABORATORIO",
    }.get(style, "INFORME DE RESULTADOS DE LABORATORIO")
    ws["C1"] = style_title
    ws["C1"].font = Font(bold=True, size=12, color=accent_hex)
    ws["C1"].alignment = Alignment(horizontal="center", vertical="center")
    ws["C3"] = f"{cfg.get('lab_name', '')}  |  {cfg.get('lab_accreditation', '')}"
    ws["C3"].font = Font(italic=True, size=8.5, color="475569")
    ws["C3"].alignment = Alignment(horizontal="center", vertical="center")

    ws["G1"] = f"INFORME: {cfg.get('report_number', '')}"
    ws["G2"] = f"FORMATO: {cfg.get('format_code', '')} · {cfg.get('format_rev', '')}"
    ws["G3"] = f"EMISIÓN: {cfg.get('date_issued', '')}"
    for ri in (1, 2, 3):
        ws[f"G{ri}"].font = Font(bold=(ri == 1), size=8.5)
        ws[f"G{ri}"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[ri].height = 19

    # Ficha técnica (filas 5-8)
    meta_rows = [
        (5, "PROYECTO:", sample.get("project_name", ""), "MUESTRA / CÓD. LAB:", f"{sample.get('name', '')} ({sample.get('lab_sample_code', '')})"),
        (6, "CLIENTE:", sample.get("client") or cfg.get("client_name", ""), "SONDEO / PROF.:", f"{sample.get('borehole', '-')} | {sample.get('depth_m', 0)} m | {sample.get('abscissa', '')}"),
        (7, "SOLICITADO POR:", cfg.get("requested_by", ""), "COND. AMBIENTALES:", f"T = {cfg.get('ambient_temp_c', '')} | HR = {cfg.get('ambient_rh_pct', '')}"),
        (8, "EQUIPOS:", f"{cfg.get('equipment_balance', '')} / {cfg.get('equipment_oven', '')}", "FECHAS REC./FIN:", f"{cfg.get('date_received', '')} / {cfg.get('date_end', '')}"),
    ]
    for ri, l1, v1, l2, v2 in meta_rows:
        ws.merge_cells(f"B{ri}:D{ri}")
        ws.merge_cells(f"F{ri}:H{ri}")
        ws[f"A{ri}"] = l1
        ws[f"A{ri}"].font = Font(bold=True, size=8.5)
        ws[f"A{ri}"].fill = sub_fill
        ws[f"B{ri}"] = v1
        ws[f"E{ri}"] = l2
        ws[f"E{ri}"].font = Font(bold=True, size=8.5)
        ws[f"E{ri}"].fill = sub_fill
        ws[f"F{ri}"] = v2
        ws.row_dimensions[ri].height = 18

    for rr in list(range(1, 4)) + list(range(5, 9)):
        for cc in range(1, 9):
            ws.cell(row=rr, column=cc).border = bdr

    # Tabla resumen (fila 10)
    r = 10
    ws.merge_cells(f"A{r}:B{r}")
    ws.merge_cells(f"C{r}:F{r}")
    ws.merge_cells(f"G{r}:H{r}")
    ws[f"A{r}"] = "Parámetro / Ensayo"
    ws[f"C{r}"] = "Resultado Obtenido"
    ws[f"G{r}"] = "Normativa Vigente"
    for cc in range(1, 9):
        c = ws.cell(row=r, column=cc)
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = bdr
    ws.row_dimensions[r].height = 20
    r += 1

    ph = res.get("phases") or {}
    ucs = res.get("ucs") or {}
    ucs_txt = f"qu = {ucs['qu_kpa']} kPa | Su = {ucs['su_kpa']} kPa | E50 = {ucs['e50_mpa']} MPa ({ucs['consistency']})" if ucs.get("has_data") else "No ensayado / Granular"
    summary_rows = [
        ("Humedad, Gs y Fases", f"wn={sample.get('wn_pct','-')}% | Gs={sample.get('gs',2.67)} | γnat={ph.get('gamma_nat_kn_m3','-')} | γd={ph.get('gamma_d_kn_m3','-')} | e0={ph.get('void_ratio_e','-')} | Sr={ph.get('saturation_sr_pct','-')}%", "INV E-122/128/733-22"),
        ("Clasificación USCS (SUCS)", f"{cl['uscs']} — {cl['uscs_name']}", "ASTM D2487-17e1"),
        ("Clasificación AASHTO", f"{cl['aashto']} | Grava {cl['gravel_pct']}% · Arena {cl['sand_pct']}% · Finos {cl['fines_pct']}%", "AASHTO M 145-91(2021) · INV E-123/214-22"),
        ("Límites Atterberg (LL / LP / IP)", f"LL = {att['ll_pct']}% | LP = {att['pl_pct']}% | IP = {att['pi_pct']}% | IL = {att['liquidity_index']}", "INV E-125/126-22 · ASTM D4318-17e1"),
        ("Compactación Proctor", f"w_opt = {pr['w_opt_pct']}% | γd_max = {pr['gamma_d_max_kn_m3']} kN/m³ ({pr['rho_d_max_g_cm3']} g/cm³)", f"{pr['method']} · ASTM D698/D1557"),
        ("CBR y Módulo Resiliente", f"CBR 95% = {cbr['cbr_95_pct']}% | CBR 98% = {cbr['cbr_98_pct']}% | Mr (95%) = {cbr['mr_95_mpa']} MPa", "INV E-148-22 · ASTM D1883-21"),
        ("Compresión Inconfinada (UCS)", ucs_txt, "INV E-152-22 · ASTM D2166-16"),
        ("Corte Directo Mohr-Coulomb", f"c' = {ds['c_kpa']} kPa | φ' = {ds['phi_deg']}° (R² = {ds['r2']})", "INV E-154-22 · ASTM D3080-11"),
        (f"Triaxial ({tx['test_type']})", f"c' = {tx['c_eff_kpa']} kPa | φ' = {tx['phi_eff_deg']}° (R² = {tx['r2']})", "INV E-153-22 · ASTM D4767-20"),
        ("Consolidación 1D", f"Cc = {con['cc']} | Cr = {con['cr']} | σ'p = {con['sigma_p_kpa']} kPa | OCR = {con['ocr']}", "INV E-151-22 · ASTM D2435-20"),
    ]
    for idx_s, (p_lbl, p_val, p_std) in enumerate(summary_rows):
        ws.merge_cells(f"A{r}:B{r}")
        ws.merge_cells(f"C{r}:F{r}")
        ws.merge_cells(f"G{r}:H{r}")
        ws[f"A{r}"] = p_lbl
        ws[f"A{r}"].font = Font(bold=True, size=9)
        ws[f"C{r}"] = p_val
        ws[f"G{r}"] = p_std
        ws[f"G{r}"].font = Font(size=8.5, color="475569")
        for cc in range(1, 9):
            if idx_s % 2 == 1:
                ws.cell(row=r, column=cc).fill = zebra_fill
            ws.cell(row=r, column=cc).border = bdr
        ws.row_dimensions[r].height = 19
        r += 1

    # Panel 4 gráficas embebido + Fotografías
    r += 1
    panel_png = _plot_4panel_summary_png(sample, res)
    im_pan = XLImage(io.BytesIO(panel_png))
    im_pan.width, im_pan.height = 560, 360
    ws.add_image(im_pan, f"A{r}")

    photos = [p for p in (sample.get("photos") or []) if decode_data_uri_image(p.get("data_uri"))][:2]
    for idx_p, ph in enumerate(photos):
        prow = r + idx_p * 10
        ws.merge_cells(f"G{prow}:H{prow}")
        ws[f"G{prow}"] = f"FOTO: {ph.get('title', '')}"
        ws[f"G{prow}"].font = Font(bold=True, size=8.5, color=accent_hex)
        _xl_embed_img(ws, ph.get("data_uri"), f"G{prow + 1}", 220, 140)

    # Firmas debajo del panel
    sig_r = r + 20
    ws.merge_cells(f"A{sig_r}:H{sig_r + 1}")
    ws[f"A{sig_r}"] = f"OBSERVACIONES:\n{cfg.get('observations', '')}"
    ws[f"A{sig_r}"].font = Font(size=8.5)
    ws[f"A{sig_r}"].alignment = Alignment(vertical="top", wrap_text=True)
    sig_r += 3
    for idx_s, (c1, c2, lbl, nm, sg) in enumerate([
        (1, 2, "EJECUTÓ / LABORATORISTA", cfg.get("operator_name", "-"), cfg.get("sig_operator_b64")),
        (3, 4, "REVISÓ / COORD. TÉCNICA", cfg.get("tech_reviewer_name", "-"), cfg.get("sig_reviewer_b64")),
        (5, 6, "REVISÓ / CALIDAD", cfg.get("qa_reviewer_name", "-"), None),
        (7, 8, "APROBÓ / DIRECTOR LAB.", cfg.get("director_name", "-"), cfg.get("sig_director_b64")),
    ]):
        ws.merge_cells(start_row=sig_r, start_column=c1, end_row=sig_r, end_column=c2)
        ws.merge_cells(start_row=sig_r + 1, start_column=c1, end_row=sig_r + 3, end_column=c2)
        ws.merge_cells(start_row=sig_r + 4, start_column=c1, end_row=sig_r + 4, end_column=c2)
        ws.cell(row=sig_r, column=c1, value=lbl).font = Font(bold=True, size=8.2)
        ws.cell(row=sig_r, column=c1).fill = sub_fill
        ws.cell(row=sig_r, column=c1).alignment = Alignment(horizontal="center", vertical="center")
        ws.cell(row=sig_r + 4, column=c1, value=nm).alignment = Alignment(horizontal="center", vertical="center")
        _xl_embed_img(ws, sg, f"{get_column_letter(c1)}{sig_r + 1}", 115, 44)
        for rr in range(sig_r, sig_r + 5):
            for cc in range(c1, c2 + 1):
                ws.cell(row=rr, column=cc).border = bdr

    for ci, wv in {1: 18, 2: 18, 3: 15, 4: 15, 5: 18, 6: 16, 7: 18, 8: 18}.items():
        ws.column_dimensions[get_column_letter(ci)].width = wv
    ws.page_setup.orientation = ws.ORIENTATION_PORTRAIT
    ws.page_setup.paperSize = ws.PAPERSIZE_LETTER
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0

    # ---- HOJAS 2-5: TABLAS FORMULADAS POR ENSAYO (COMPATIBILIDAD TOTAL) ----
    def _style_data_sheet(sheet, n_cols: int):
        for cc in range(1, n_cols + 1):
            c = sheet.cell(1, cc)
            c.fill = hdr_fill
            c.font = hdr_font
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.border = bdr
            sheet.column_dimensions[get_column_letter(cc)].width = 18
        for rr in range(2, sheet.max_row + 1):
            for cc in range(1, n_cols + 1):
                sheet.cell(rr, cc).border = bdr

    ws2 = wb.create_sheet("Granulometria_Atterberg")
    ws2.append(["Tamiz (INV E-123-22)", "Abertura (mm)", "% Pasa", "% Retenido Acum."])
    for idx, s in enumerate(sample.get("sieves") or [], start=2):
        ws2.append([s.get("label", ""), s.get("mm"), s.get("pct_pass"), f"=100-C{idx}"])
    _style_data_sheet(ws2, 4)

    ws3 = wb.create_sheet("Proctor_CBR")
    ws3.append(["Humedad w (%)", "γd (kN/m³)", "γh calculado (kN/m³)", "ρd (g/cm³)"])
    for idx, p in enumerate(pr["points"], start=2):
        ws3.append([p["w_pct"], p["gamma_d_kn_m3"], f"=B{idx}*(1+A{idx}/100)", f"=B{idx}/9.81"])
    _style_data_sheet(ws3, 4)

    ws4 = wb.create_sheet("Corte_MohrCoulomb")
    ws4.append(["σ'n (kPa)", "τ pico (kPa)", "Ajuste τ_calc (kPa)"])
    n_ds = len(ds["points"])
    for idx, p in enumerate(ds["points"], start=2):
        ws4.append([p["sigma_n_kpa"], p["tau_peak_kpa"], f"=INTERCEPT($B$2:$B${n_ds+1},$A$2:$A${n_ds+1})+SLOPE($B$2:$B${n_ds+1},$A$2:$A${n_ds+1})*A{idx}"])
    _style_data_sheet(ws4, 3)

    ws5 = wb.create_sheet("Consolidacion_1D")
    ws5.append(["σ'v (kPa)", "Relación de vacíos e", "log10(σ'v)"])
    for idx, p in enumerate(con["loads"], start=2):
        ws5.append([p["sigma_kpa"], p["e"], f"=LOG10(A{idx})"])
    _style_data_sheet(ws5, 3)

    if ucs.get("has_data") and ucs.get("points"):
        ws6 = wb.create_sheet("Compresion_Inconfinada")
        ws6.append(["Deformación Axial ε (%)", "Esfuerzo Axial σ (kPa)", "Relación σ/qu (%)"])
        n_u = len(ucs["points"])
        for idx, p in enumerate(ucs["points"], start=2):
            ws6.append([p["strain_pct"], p["stress_kpa"], f"=IF(MAX($B$2:$B${n_u+1})>0,B{idx}/MAX($B$2:$B${n_u+1})*100,0)"])
        _style_data_sheet(ws6, 3)

    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()


# ==============================================================================
# CUADRO RESUMEN GENERAL DE RESULTADOS DE LABORATORIO (MULTI-MUESTRA PDF + XLSX)
# ==============================================================================

def build_campaign_summary_pdf(
    samples: list[dict[str, Any]],
    results_map: dict[int, dict[str, Any]],
    report_config: dict[str, Any] | None = None,
) -> bytes:
    """Genera el Cuadro Resumen General de Resultados de Laboratorio (Carta Apaisada) consolidando todas las muestras."""
    cfg = merge_lab_config(report_config)
    pdf = FPDF(orientation="L", unit="mm", format="Letter")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()
    m = 9.0
    pw = 279.4 - 2 * m  # 261.4 mm

    # Encabezado corporativo 3 bloques
    y = m
    h_hdr = 20.0
    w_l, w_r = 42.0, 50.0
    w_c = pw - w_l - w_r
    pdf.set_draw_color(30, 41, 59)
    pdf.set_line_width(0.28)
    pdf.rect(m, y, w_l, h_hdr)
    if not place_pdf_image_fit(pdf, cfg.get("logo_lab_b64"), m + 2, y + 1.5, w_l - 4, h_hdr - 3):
        pdf.set_xy(m + 2, y + 5.5)
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(20, 52, 82)
        pdf.multi_cell(w_l - 4, 3.6, _pdf_safe(cfg.get("lab_name", "BENCHLINE GEOLAB")[:34]), align="C")

    pdf.set_fill_color(20, 52, 82)
    pdf.rect(m + w_l, y, w_c, 7.6, style="FD")
    pdf.set_xy(m + w_l + 1, y + 1.5)
    pdf.set_font("Helvetica", "B", 9.6)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(w_c - 2, 4.8, "CUADRO RESUMEN GENERAL DE RESULTADOS DE LABORATORIO", align="C")

    pdf.rect(m + w_l, y + 7.6, w_c, h_hdr - 7.6)
    pdf.set_xy(m + w_l + 1, y + 8.6)
    pdf.set_font("Helvetica", "B", 7.6)
    pdf.set_text_color(20, 32, 46)
    pdf.cell(w_c - 2, 4.2, _pdf_safe(cfg.get("lab_name", "")), align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
    pdf.set_x(m + w_l + 1)
    pdf.set_font("Helvetica", "I", 6.8)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(w_c - 2, 3.8, "Normativa: INVIAS 2022 (INV E-122 a E-154-22) y ASTM Vigentes | Caracterizacion, Compactacion, Resistencia y Consolidacion", align="C")

    xr = m + w_l + w_c
    pdf.rect(xr, y, w_r, h_hdr)
    has_cl = place_pdf_image_fit(pdf, cfg.get("logo_client_b64"), xr + 2, y + 1.0, w_r - 4, 8.5)
    pdf.set_text_color(17, 24, 39)
    pdf.set_xy(xr + 1.5, y + (10.0 if has_cl else 2.5))
    pdf.set_font("Helvetica", "B", 6.8)
    pdf.cell(w_r - 3, 3.4, _pdf_safe(f"INFORME: {cfg.get('report_number', 'INF-LAB-001')}"), align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
    pdf.set_x(xr + 1.5)
    pdf.set_font("Helvetica", "", 6.4)
    pdf.cell(w_r - 3, 3.2, _pdf_safe(f"{cfg.get('format_code', '')} | {cfg.get('date_issued', '')}"), align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
    if not has_cl:
        pdf.set_x(xr + 1.5)
        pdf.cell(w_r - 3, 3.2, _pdf_safe(f"Muestras consolidadas: {len(samples)}"), align="C")

    y += h_hdr
    first_proj = (samples[0].get("project_name") if samples else "") or cfg.get("contract_code", "")
    pdf.set_fill_color(241, 245, 249)
    pdf.set_xy(m, y)
    pdf.set_font("Helvetica", "B", 7.0)
    pdf.cell(24, 5.0, "PROYECTO:", border=1, fill=True)
    pdf.set_font("Helvetica", "", 7.0)
    pdf.cell(108, 5.0, _pdf_safe(str(first_proj)[:68]), border=1)
    pdf.set_font("Helvetica", "B", 7.0)
    pdf.cell(22, 5.0, "CLIENTE:", border=1, fill=True)
    pdf.set_font("Helvetica", "", 7.0)
    pdf.cell(60, 5.0, _pdf_safe(str(cfg.get("client_name", ""))[:36]), border=1)
    pdf.set_font("Helvetica", "B", 7.0)
    pdf.cell(20, 5.0, "CONTRATO:", border=1, fill=True)
    pdf.set_font("Helvetica", "", 7.0)
    pdf.cell(pw - 234, 5.0, _pdf_safe(str(cfg.get("contract_code", ""))[:18]), border=1)
    y += 7.5

    # Tabla Maestra Consolidada (suma exacta = 261.4 mm)
    cols = [
        ("Muestra / Cod.", 30.0, "L"),
        ("Sondeo", 17.0, "C"),
        ("Prof\n(m)", 11.4, "R"),
        ("wn\n(%)", 11.0, "R"),
        ("g_nat\nkN/m3", 12.0, "R"),
        ("e0 /\nSr%", 16.0, "C"),
        ("Finos\n#200%", 12.0, "R"),
        ("LL / LP /\nIP (%)", 19.0, "C"),
        ("USCS", 13.0, "C"),
        ("AASHTO", 18.0, "C"),
        ("w_opt /\ngd max", 19.0, "C"),
        ("CBR 95\n(%)", 13.0, "R"),
        ("qu / Su\n(kPa)", 19.0, "C"),
        ("c' / phi'\n(CD)", 21.0, "C"),
        ("Cc / OCR", 18.0, "C"),
        ("Estado / Cons.", 22.0, "C"),
    ]
    pdf.set_fill_color(20, 52, 82)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 6.2)
    cx = m
    h_th = 9.5
    for lbl, cw, _ in cols:
        pdf.rect(cx, y, cw, h_th, style="FD")
        pdf.set_xy(cx + 0.3, y + (2.8 if "\n" not in lbl else 1.4))
        pdf.multi_cell(cw - 0.6, 3.2, _pdf_safe(lbl), align="C")
        cx += cw
    y += h_th

    pdf.set_text_color(17, 24, 39)
    pdf.set_font("Helvetica", "", 6.4)
    wns, fins, cbrs, cs, phis = [], [], [], [], []
    for idx_s, s in enumerate(samples):
        r = results_map.get(s.get("id", idx_s), {})
        cl = r.get("classification") or {}
        att = cl.get("atterberg") or {}
        pr = r.get("proctor") or {}
        cbr = r.get("cbr") or {}
        ds = r.get("direct_shear") or {}
        con = r.get("consolidation") or {}
        ucs = r.get("ucs") or {}
        ph = r.get("phases") or {}

        wn = float(s.get("wn_pct") or 0)
        wns.append(wn)
        fins.append(float(cl.get("fines_pct") or 0))
        cbrs.append(float(cbr.get("cbr_95_pct") or 0))
        cs.append(float(ds.get("c_kpa") or 0))
        phis.append(float(ds.get("phi_deg") or 0))

        fill = idx_s % 2 == 1
        pdf.set_fill_color(248, 250, 252) if fill else pdf.set_fill_color(255, 255, 255)
        short_nm = str(s.get("name", "")).split("·")[0].strip()[:10]
        code_lbl = f"{str(s.get('lab_sample_code') or '').strip()} ({short_nm})".strip()
        state_lbl = str(ucs.get("consistency") if ucs.get("has_data") else cl.get("subgrade_rating", "-"))
        if len(state_lbl) > 14:
            state_lbl = state_lbl.split()[0]
        vals = [
            code_lbl[:22],
            str(s.get("borehole") or "-")[:11],
            f"{float(s.get('depth_m') or 0):.1f}",
            f"{wn:.1f}",
            f"{ph.get('gamma_nat_kn_m3', '-')}",
            f"{ph.get('void_ratio_e', '-')}/{ph.get('saturation_sr_pct', '-')}%",
            f"{cl.get('fines_pct', '-')}",
            f"{att.get('ll_pct', '-')}/{att.get('pl_pct', '-')}/{att.get('pi_pct', '-')}",
            str(cl.get("uscs") or "-"),
            str(cl.get("aashto") or "-")[:11],
            f"{pr.get('w_opt_pct', '-')}%/{pr.get('gamma_d_max_kn_m3', '-')}",
            f"{cbr.get('cbr_95_pct', '-')}",
            f"{ucs['qu_kpa']}/{ucs['su_kpa']}" if ucs.get("has_data") else "N/A",
            f"{ds.get('c_kpa', '-')}/{ds.get('phi_deg', '-')}d",
            f"{con.get('cc', '-')}/{con.get('ocr', '-')}",
            state_lbl[:14],
        ]
        cx = m
        for (_, cw, al), v in zip(cols, vals):
            pdf.set_xy(cx, y)
            pdf.cell(cw, 5.8, _pdf_safe(v), border=1, align=al, fill=fill)
            cx += cw
        y += 5.8

    # Fila estadística de resumen
    if samples:
        avg = lambda arr: round(sum(arr) / max(len(arr), 1), 1)
        pdf.set_fill_color(226, 232, 240)
        pdf.set_font("Helvetica", "B", 6.4)
        pdf.set_xy(m, y)
        pdf.cell(58.4, 6.0, f"PROMEDIO CAMPAÑA ({len(samples)} muestras)", border=1, align="R", fill=True)
        pdf.cell(11.0, 6.0, f"{avg(wns):.1f}", border=1, align="R", fill=True)
        pdf.cell(28.0, 6.0, "-", border=1, align="C", fill=True)
        pdf.cell(12.0, 6.0, f"{avg(fins):.1f}", border=1, align="R", fill=True)
        pdf.cell(69.0, 6.0, "-", border=1, align="C", fill=True)
        pdf.cell(13.0, 6.0, f"{avg(cbrs):.1f}", border=1, align="R", fill=True)
        pdf.cell(19.0, 6.0, "-", border=1, align="C", fill=True)
        pdf.cell(21.0, 6.0, f"{avg(cs):.1f}/{avg(phis):.1f}d", border=1, align="C", fill=True)
        pdf.cell(40.0, 6.0, "Consolidado INVIAS 2022", border=1, align="C", fill=True)
        y += 8.0

    # Observaciones + 4 firmas fijas en la parte inferior
    sig_y = max(y + 18.0, 215.9 - 33.0)
    if sig_y > 184.0:
        pdf.add_page()
        sig_y = 24.0
    obs_y = max(y + 2.0, sig_y - 21.0)
    pdf.set_xy(m, obs_y)
    pdf.set_font("Helvetica", "B", 6.8)
    pdf.cell(pw, 3.8, "OBSERVACIONES GENERALES DE CAMPAÑA:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(m)
    pdf.set_font("Helvetica", "", 6.4)
    pdf.multi_cell(pw, 3.1, _pdf_safe(str(cfg.get("observations") or "")[:440]))

    sw = pw / 4.0
    roles = [
        ("EJECUTO / LABORATORISTA", cfg.get("operator_name", "-"), cfg.get("sig_operator_b64")),
        ("REVISO / COORD. TECNICA", cfg.get("tech_reviewer_name", "-"), cfg.get("sig_reviewer_b64")),
        ("REVISO / CALIDAD", cfg.get("qa_reviewer_name", "-"), None),
        ("APROBO / DIRECTOR LAB.", cfg.get("director_name", "-"), cfg.get("sig_director_b64")),
    ]
    for idx_r, (lbl, nm, sg) in enumerate(roles):
        sx = m + idx_r * sw
        pdf.rect(sx, sig_y, sw, 21.0)
        pdf.set_fill_color(241, 245, 249)
        pdf.set_xy(sx, sig_y)
        pdf.set_font("Helvetica", "B", 6.2)
        pdf.cell(sw, 4.2, _pdf_safe(lbl), border=1, align="C", fill=True)
        place_pdf_image_fit(pdf, sg, sx + 6, sig_y + 4.6, sw - 12, 10.2)
        pdf.line(sx + 6, sig_y + 15.6, sx + sw - 6, sig_y + 15.6)
        pdf.set_xy(sx + 1, sig_y + 16.2)
        pdf.set_font("Helvetica", "", 6.0)
        pdf.cell(sw - 2, 3.8, _pdf_safe(str(nm)[:42]), align="C")

    return bytes(pdf.output())


def build_campaign_summary_xlsx(
    samples: list[dict[str, Any]],
    results_map: dict[int, dict[str, Any]],
    report_config: dict[str, Any] | None = None,
) -> bytes:
    """Genera el Cuadro Resumen General de Resultados de Laboratorio en Excel (.xlsx) con logos y fórmulas estadísticas."""
    cfg = merge_lab_config(report_config)
    wb = Workbook()
    ws = wb.active
    ws.title = "Cuadro_Resumen_General"
    ws.views.sheetView[0].showGridLines = True

    thin = Side(style="thin", color="475569")
    bdr = Border(left=thin, right=thin, top=thin, bottom=thin)
    hdr_fill = PatternFill("solid", fgColor="143452")
    sub_fill = PatternFill("solid", fgColor="E2E8F0")
    zebra_fill = PatternFill("solid", fgColor="F8FAFC")
    stat_fill = PatternFill("solid", fgColor="EBF5FF")

    ws.merge_cells("A1:C3")
    ws.merge_cells("D1:M2")
    ws.merge_cells("D3:M3")
    ws.merge_cells("N1:P3")
    ws["A1"] = cfg.get("lab_name", "BENCHLINE GEOLAB")
    ws["A1"].font = Font(bold=True, size=9, color="143452")
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    if _xl_embed_img(ws, cfg.get("logo_lab_b64"), "A1", 130, 50):
        ws["A1"] = ""
    ws["D1"] = "CUADRO RESUMEN GENERAL DE RESULTADOS DE LABORATORIO (INVIAS 2022 / ASTM)"
    ws["D1"].font = Font(bold=True, size=12, color="143452")
    ws["D1"].alignment = Alignment(horizontal="center", vertical="center")
    ws["D3"] = f"{cfg.get('lab_name', '')}  |  Cliente: {cfg.get('client_name', '')}  |  Contrato: {cfg.get('contract_code', '')}"
    ws["D3"].font = Font(italic=True, size=8.5, color="475569")
    ws["D3"].alignment = Alignment(horizontal="center", vertical="center")
    ws["N1"] = f"Informe: {cfg.get('report_number', '')}\nEmisión: {cfg.get('date_issued', '')}\nMuestras: {len(samples)}"
    ws["N1"].font = Font(bold=True, size=8.5)
    ws["N1"].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for ri in (1, 2, 3):
        ws.row_dimensions[ri].height = 18
        for cc in range(1, 17):
            ws.cell(ri, cc).border = bdr

    headers = [
        "Cód. Lab.", "Muestra", "Sondeo", "Prof (m)", "wn (%)", "γnat (kN/m³)",
        "e0", "Finos #200 (%)", "LL (%)", "IP (%)", "USCS", "AASHTO",
        "CBR 95% (%)", "qu (kPa)", "c' (kPa)", "φ' (°)",
    ]
    r_hdr = 5
    ws.row_dimensions[r_hdr].height = 24
    for ci, h in enumerate(headers, start=1):
        c = ws.cell(r_hdr, ci, h)
        c.fill = hdr_fill
        c.font = Font(bold=True, color="FFFFFF", size=8.8)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = bdr

    r_start = 6
    r = r_start
    for idx_s, s in enumerate(samples):
        res = results_map.get(s.get("id", idx_s), {})
        cl = res.get("classification") or {}
        att = cl.get("atterberg") or {}
        cbr = res.get("cbr") or {}
        ds = res.get("direct_shear") or {}
        ucs = res.get("ucs") or {}
        ph = res.get("phases") or {}
        vals = [
            s.get("lab_sample_code", ""),
            s.get("name", ""),
            s.get("borehole", "-"),
            float(s.get("depth_m") or 0),
            float(s.get("wn_pct") or 0),
            float(ph.get("gamma_nat_kn_m3") or 0),
            float(ph.get("void_ratio_e") or 0),
            float(cl.get("fines_pct") or 0),
            float(att.get("ll_pct") or 0),
            float(att.get("pi_pct") or 0),
            cl.get("uscs", "-"),
            cl.get("aashto", "-"),
            float(cbr.get("cbr_95_pct") or 0),
            float(ucs["qu_kpa"]) if ucs.get("has_data") else None,
            float(ds.get("c_kpa") or 0),
            float(ds.get("phi_deg") or 0),
        ]
        for ci, v in enumerate(vals, start=1):
            c = ws.cell(r, ci, v)
            c.font = Font(size=8.8, bold=(ci in (11,)))
            c.alignment = Alignment(horizontal="left" if ci <= 2 else ("center" if ci in (3, 11, 12) else "right"), vertical="center")
            if ci in (4, 5, 6, 8, 9, 10, 13, 14, 15, 16) and v is not None:
                c.number_format = "0.0"
            elif ci == 7 and v is not None:
                c.number_format = "0.000"
            if idx_s % 2 == 1:
                c.fill = zebra_fill
            c.border = bdr
        ws.row_dimensions[r].height = 18
        r += 1

    r_end = max(r_start, r - 1)
    # Filas de estadísticas con fórmulas vivas de Excel
    for stat_lbl, fn in [("PROMEDIO", "AVERAGE"), ("MÍNIMO", "MIN"), ("MÁXIMO", "MAX")]:
        ws.merge_cells(f"A{r}:C{r}")
        ws[f"A{r}"] = stat_lbl
        ws[f"A{r}"].font = Font(bold=True, size=8.8, color="143452")
        ws[f"A{r}"].alignment = Alignment(horizontal="right", vertical="center")
        for ci in range(4, 17):
            col_l = get_column_letter(ci)
            c = ws.cell(r, ci)
            if ci in (11, 12):
                c.value = "-"
                c.alignment = Alignment(horizontal="center", vertical="center")
            else:
                c.value = f"=IFERROR({fn}({col_l}{r_start}:{col_l}{r_end}),0)"
                c.number_format = "0.000" if ci == 7 else "0.0"
                c.alignment = Alignment(horizontal="right", vertical="center")
            c.font = Font(bold=True, size=8.8)
        for cc in range(1, 17):
            ws.cell(r, cc).fill = stat_fill
            ws.cell(r, cc).border = bdr
        ws.row_dimensions[r].height = 18
        r += 1

    widths = {1: 13, 2: 28, 3: 12, 4: 9, 5: 9, 6: 12, 7: 9, 8: 12, 9: 9, 10: 9, 11: 9, 12: 14, 13: 11, 14: 10, 15: 10, 16: 9}
    for ci, wv in widths.items():
        ws.column_dimensions[get_column_letter(ci)].width = wv
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_LETTER
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0

    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()


def build_slope_material_export(sample: dict[str, Any], res: dict[str, Any]) -> dict[str, Any]:
    """Genera objeto de material directamente importable en Benchline Slope."""
    cl = res["classification"]
    ds = res["direct_shear"]
    pr = res["proctor"]
    ph = res.get("phases") or {}
    gd = pr["gamma_d_max_kn_m3"] or 17.5
    wn = float(sample.get("wn_pct") or pr["w_opt_pct"] or 15.0)
    gamma_nat = float(ph.get("gamma_nat_kn_m3") or round(min(23.5, max(14.5, gd * (1.0 + min(wn, 35.0) / 100.0))), 2))
    return {
        "source": "Benchline GeoLab v1.3.0",
        "id": f"geolab_{cl['uscs'].lower()}",
        "name": f"{sample.get('name', 'Muestra')} ({cl['uscs']})",
        "uscs": cl["uscs"],
        "aashto": cl["aashto"],
        "model": "mohr_coulomb",
        "c_kpa": ds["c_kpa"],
        "phi_deg": ds["phi_deg"],
        "gamma_nat": gamma_nat,
        "gamma_sat": round(gamma_nat + 1.1, 2),
        "cbr_95_pct": res["cbr"]["cbr_95_pct"],
        "mr_mpa": res["cbr"]["mr_95_mpa"],
        "cc": res["consolidation"]["cc"],
        "ocr": res["consolidation"]["ocr"],
        "qu_kpa": (res.get("ucs") or {}).get("qu_kpa", 0.0),
    }
