"""Exportadores de GeoLab: Informe PDF 240 DPI, Excel Formulado (5 hojas) y Puente de Material para Slope."""

from __future__ import annotations

import io
import math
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
from fpdf import FPDF, XPos, YPos
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill


def _pdf_safe(txt: Any) -> str:
    s = str(txt or "").replace("—", "-").replace("–", "-").replace("°", " deg").replace("·", "|").replace("µ", "u").replace("σ", "sigma").replace("φ", "phi").replace("τ", "tau").replace("γ", "gamma")
    return s.encode("latin-1", "replace").decode("latin-1")


def build_lab_pdf(sample: dict[str, Any], res: dict[str, Any]) -> bytes:
    """Genera memoria de laboratorio PDF 240 DPI con 4 gráficas técnicas y tabla normativa INV E / ASTM."""
    cl = res["classification"]
    att = cl["atterberg"]
    pr = res["proctor"]
    cbr = res["cbr"]
    ds = res["direct_shear"]
    con = res["consolidation"]

    fig, axes = plt.subplots(2, 2, figsize=(9.2, 6.4), dpi=240)
    # 1. Granulometría
    ax = axes[0, 0]
    svs = sorted([s for s in (sample.get("sieves") or []) if float(s.get("mm") or 0) > 0], key=lambda x: float(x["mm"]))
    if svs:
        ax.semilogx([float(s["mm"]) for s in svs], [float(s["pct_pass"]) for s in svs], marker="o", color="#145388", linewidth=2)
        ax.invert_xaxis()
    ax.set_title(f"Granulometría · {cl['uscs']} / {cl['aashto']}", fontsize=9, fontweight="bold")
    ax.set_xlabel("Diámetro (mm)", fontsize=8)
    ax.set_ylabel("% Pasa", fontsize=8)
    ax.set_ylim(0, 105)
    ax.grid(True, which="both", linestyle=":", alpha=0.5)

    # 2. Proctor + ZAV
    ax = axes[0, 1]
    if pr["curve"]:
        ax.plot([c["w_pct"] for c in pr["curve"]], [c["gamma_d_kn_m3"] for c in pr["curve"]], color="#0f766e", linewidth=2, label="Ajuste Proctor")
        ax.plot([c["w_pct"] for c in pr["zav_curve"]], [c["gamma_d_kn_m3"] for c in pr["zav_curve"]], linestyle="--", color="#0284c7", linewidth=1.3, label="ZAV (Sr=100%)")
        ax.scatter([p["w_pct"] for p in pr["points"]], [p["gamma_d_kn_m3"] for p in pr["points"]], color="#dc2626", s=24, zorder=4)
    ax.set_title(f"Compactación · w_opt={pr['w_opt_pct']}% · yd_max={pr['gamma_d_max_kn_m3']}", fontsize=9, fontweight="bold")
    ax.set_xlabel("Humedad w (%)", fontsize=8)
    ax.set_ylabel("γd (kN/m³)", fontsize=8)
    ax.legend(fontsize=7)
    ax.grid(True, linestyle=":", alpha=0.5)

    # 3. Corte Directo Mohr-Coulomb
    ax = axes[1, 0]
    if ds["points"]:
        ax.scatter([p["sigma_n_kpa"] for p in ds["points"]], [p["tau_peak_kpa"] for p in ds["points"]], color="#dc2626", s=28)
        ax.plot([e["sigma_n_kpa"] for e in ds["envelope"]], [e["tau_kpa"] for e in ds["envelope"]], color="#145388", linewidth=2)
    ax.set_title(f"Mohr-Coulomb · c'={ds['c_kpa']} kPa · φ'={ds['phi_deg']}° (R²={ds['r2']})", fontsize=9, fontweight="bold")
    ax.set_xlabel("σ'n (kPa)", fontsize=8)
    ax.set_ylabel("τ pico (kPa)", fontsize=8)
    ax.grid(True, linestyle=":", alpha=0.5)

    # 4. Consolidación 1D e - log sigma
    ax = axes[1, 1]
    if con["loads"]:
        ax.semilogx([p["sigma_kpa"] for p in con["loads"]], [p["e"] for p in con["loads"]], marker="o", color="#b45309", linewidth=2, label="Carga")
    if con["unloads"]:
        ax.semilogx([p["sigma_kpa"] for p in con["unloads"]], [p["e"] for p in con["unloads"]], marker="s", linestyle="--", color="#64748b", linewidth=1.4, label="Descarga")
    if con["sigma_p_kpa"] > 0:
        ax.axvline(con["sigma_p_kpa"], color="#dc2626", linestyle=":", linewidth=1.3, label=f"σ'p={con['sigma_p_kpa']} kPa")
    ax.set_title(f"Consolidación 1D · Cc={con['cc']} · OCR={con['ocr']}", fontsize=9, fontweight="bold")
    ax.set_xlabel("Esfuerzo vertical σ'v (kPa)", fontsize=8)
    ax.set_ylabel("Relación de vacíos e", fontsize=8)
    ax.legend(fontsize=7)
    ax.grid(True, which="both", linestyle=":", alpha=0.5)

    fig.tight_layout()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpd:
        img_p = Path(tmpd) / "geolab_panel.png"
        fig.savefig(img_p, dpi=240)
        plt.close(fig)

        pdf = FPDF(orientation="P", unit="mm", format="Letter")
        pdf.set_auto_page_break(auto=True, margin=14)
        pdf.add_page()
        pdf.set_fill_color(20, 83, 136)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 9, _pdf_safe(f"BENCHLINE GEOLAB v1.0.0 | INFORME DE LABORATORIO DE SUELOS (INV E / ASTM)"), new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=True)
        pdf.set_text_color(20, 25, 35)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.cell(0, 6, _pdf_safe(f"Muestra: {sample.get('name')} | Proyecto: {sample.get('project_name', '')}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.cell(0, 6, _pdf_safe(f"Sondeo/Origen: {sample.get('borehole', '-')} | Profundidad: {sample.get('depth_m', 0)} m | Humedad natural wn: {sample.get('wn_pct', '-')}% | Gs: {sample.get('gs', 2.67)}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(2)
        pdf.image(str(img_p), x=12, w=190)
        pdf.ln(3)

        pdf.set_font("Helvetica", "B", 9.5)
        pdf.cell(0, 6, "RESUMEN NORMATIVO DE RESULTADOS (ASTM / INVIAS INV E)", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        rows = [
            ("Clasificacion USCS (ASTM D2487)", f"{cl['uscs']} - {cl['uscs_name']}"),
            ("Clasificacion AASHTO M 145", f"{cl['aashto']} | Grava {cl['gravel_pct']}% / Arena {cl['sand_pct']}% / Finos {cl['fines_pct']}%"),
            ("Limites Atterberg (INV E-125/126)", f"LL = {att['ll_pct']}% | LP = {att['pl_pct']}% | IP = {att['pi_pct']}% | IL = {att['liquidity_index']}"),
            ("Compactacion Proctor (INV E-141/142)", f"w_opt = {pr['w_opt_pct']}% | gamma_d_max = {pr['gamma_d_max_kn_m3']} kN/m3 ({pr['rho_d_max_g_cm3']} g/cm3)"),
            ("Relacion de Soporte CBR (INV E-148)", f"CBR 95% = {cbr['cbr_95_pct']}% | CBR 98% = {cbr['cbr_98_pct']}% | Mr (95%) = {cbr['mr_95_mpa']} MPa"),
            ("Corte Directo Mohr-Coulomb (INV E-154)", f"c' = {ds['c_kpa']} kPa | phi' = {ds['phi_deg']} deg | R2 = {ds['r2']}"),
            ("Triaxial (ASTM D4767)", f"Tipo {res['triaxial']['test_type']} | c' = {res['triaxial']['c_eff_kpa']} kPa | phi' = {res['triaxial']['phi_eff_deg']} deg"),
            ("Consolidacion 1D (INV E-151)", f"Cc = {con['cc']} | Cr = {con['cr']} | sigma'_p = {con['sigma_p_kpa']} kPa | OCR = {con['ocr']} | Cv = {con['cv_m2_yr']} m2/ano"),
        ]
        pdf.set_font("Helvetica", "", 8.5)
        for lbl, val in rows:
            pdf.cell(68, 5.5, _pdf_safe(lbl), border=1)
            pdf.cell(122, 5.5, _pdf_safe(val), border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        return bytes(pdf.output())


def build_lab_xlsx(sample: dict[str, Any], res: dict[str, Any]) -> bytes:
    """Genera libro Excel formulado de 5 hojas con resultados normativos de laboratorio."""
    wb = Workbook()
    hdr_fill = PatternFill("solid", fgColor="145388")
    hdr_font = Font(bold=True, color="FFFFFF")

    ws = wb.active
    ws.title = "Resumen_Lab"
    cl = res["classification"]
    att = cl["atterberg"]
    pr = res["proctor"]
    cbr = res["cbr"]
    ds = res["direct_shear"]
    con = res["consolidation"]
    ws.append(["Parámetro / Ensayo", "Resultado", "Norma"])
    for c_i in range(1, 4):
        ws.cell(1, c_i).fill = hdr_fill
        ws.cell(1, c_i).font = hdr_font
    for r in [
        ["Muestra", sample.get("name"), ""],
        ["USCS (SUCS)", f"{cl['uscs']} — {cl['uscs_name']}", "ASTM D2487"],
        ["AASHTO", cl["aashto"], "AASHTO M 145"],
        ["LL / LP / IP (%)", f"{att['ll_pct']} / {att['pl_pct']} / {att['pi_pct']}", "INV E-125/126"],
        ["Proctor w_opt (%) / yd_max (kN/m³)", f"{pr['w_opt_pct']} / {pr['gamma_d_max_kn_m3']}", pr["method"]],
        ["CBR 95% / CBR 98% / Mr (MPa)", f"{cbr['cbr_95_pct']}% / {cbr['cbr_98_pct']}% / {cbr['mr_95_mpa']}", "INV E-148"],
        ["Corte Directo c' (kPa) / φ' (°)", f"{ds['c_kpa']} / {ds['phi_deg']}", "INV E-154"],
        ["Consolidación Cc / Cr / σ'p (kPa) / OCR", f"{con['cc']} / {con['cr']} / {con['sigma_p_kpa']} / {con['ocr']}", "INV E-151"],
    ]:
        ws.append(r)

    ws2 = wb.create_sheet("Granulometria_Atterberg")
    ws2.append(["Tamiz", "Abertura (mm)", "% Pasa", "% Retenido Acum."])
    for idx, s in enumerate(sample.get("sieves") or [], start=2):
        ws2.append([s.get("label", ""), s.get("mm"), s.get("pct_pass"), f"=100-C{idx}"])

    ws3 = wb.create_sheet("Proctor_CBR")
    ws3.append(["Humedad w (%)", "γd (kN/m³)", "γh calculado (kN/m³)", "ρd (g/cm³)"])
    for idx, p in enumerate(pr["points"], start=2):
        ws3.append([p["w_pct"], p["gamma_d_kn_m3"], f"=B{idx}*(1+A{idx}/100)", f"=B{idx}/9.81"])

    ws4 = wb.create_sheet("Corte_MohrCoulomb")
    ws4.append(["σ'n (kPa)", "τ pico (kPa)", "Ajuste τ_calc (kPa)"])
    n_ds = len(ds["points"])
    for idx, p in enumerate(ds["points"], start=2):
        ws4.append([p["sigma_n_kpa"], p["tau_peak_kpa"], f"=INTERCEPT($B$2:$B${n_ds+1},$A$2:$A${n_ds+1})+SLOPE($B$2:$B${n_ds+1},$A$2:$A${n_ds+1})*A{idx}"])

    ws5 = wb.create_sheet("Consolidacion_1D")
    ws5.append(["σ'v (kPa)", "Relación de vacíos e", "log10(σ'v)"])
    for idx, p in enumerate(con["loads"], start=2):
        ws5.append([p["sigma_kpa"], p["e"], f"=LOG10(A{idx})"])

    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()


def build_slope_material_export(sample: dict[str, Any], res: dict[str, Any]) -> dict[str, Any]:
    """Genera objeto de material directamente importable en Benchline Slope."""
    cl = res["classification"]
    ds = res["direct_shear"]
    pr = res["proctor"]
    gd = pr["gamma_d_max_kn_m3"] or 17.5
    wn = float(sample.get("wn_pct") or pr["w_opt_pct"] or 15.0)
    gamma_nat = round(min(23.5, max(14.5, gd * (1.0 + min(wn, 35.0) / 100.0))), 2)
    return {
        "source": "Benchline GeoLab v1.0.0",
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
    }
