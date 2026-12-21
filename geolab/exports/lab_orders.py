"""Exportación de Órdenes de Ensayo de Laboratorio (PDF y Excel con fórmulas) e importación .georder desde Benchline Logs."""

from __future__ import annotations

import base64
import io
from typing import Any

import openpyxl
from fpdf import FPDF, XPos, YPos
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from PIL import Image

LAB_TEST_CATALOG: dict[str, list[dict[str, str]]] = {
    "suelos": [
        {"key": "w_nat", "short": "Hum. Nat.", "std": "INV E-122-22", "astm": "ASTM D2216-19", "name": "Humedad Natural"},
        {"key": "gran_lav", "short": "Granulom. #200", "std": "INV E-123/214-22", "astm": "ASTM D6913-17", "name": "Granulometría con Lavado #200"},
        {"key": "atterberg", "short": "Límites LL/LP", "std": "INV E-125/126-22", "astm": "ASTM D4318-17e1", "name": "Límites de Atterberg"},
        {"key": "peso_unit", "short": "Peso Unit.", "std": "INV E-733-22", "astm": "ASTM D7263-21", "name": "Peso Unitario / Densidad"},
        {"key": "gs", "short": "Grav. Esp. Gs", "std": "INV E-128-22", "astm": "ASTM D854-23", "name": "Gravedad Específica"},
        {"key": "mat_org", "short": "Mat. Org.", "std": "INV E-121-22", "astm": "ASTM D2974-20", "name": "Materia Orgánica"},
        {"key": "qu", "short": "Comp. Inconf.", "std": "INV E-152-22", "astm": "ASTM D2166-16", "name": "Compresión Inconfinada"},
        {"key": "corte_dir", "short": "Corte Directo", "std": "INV E-154-22", "astm": "ASTM D3080-11", "name": "Corte Directo CD/CU"},
        {"key": "triaxial", "short": "Triaxial CU/CD", "std": "INV E-153-22", "astm": "ASTM D4767-20", "name": "Triaxial CU / CD"},
        {"key": "consolidacion", "short": "Consolid. 1D", "std": "INV E-151-22", "astm": "ASTM D2435-20", "name": "Consolidación 1D"},
        {"key": "expansion", "short": "Expansión", "std": "INV E-132-22", "astm": "ASTM D4546-21", "name": "Expansión Libre"},
    ],
    "pavimentos": [
        {"key": "w_nat", "short": "Hum. Nat.", "std": "INV E-122-22", "astm": "ASTM D2216-19", "name": "Humedad Natural"},
        {"key": "gran_lav", "short": "Granulom. #200", "std": "INV E-123/214-22", "astm": "ASTM D6913-17", "name": "Granulometría con Lavado #200"},
        {"key": "atterberg", "short": "Límites LL/LP", "std": "INV E-125/126-22", "astm": "ASTM D4318-17e1", "name": "Límites de Consistencia"},
        {"key": "proctor_est", "short": "Proctor Est.", "std": "INV E-141-22", "astm": "ASTM D698-12(21)", "name": "Proctor Estándar"},
        {"key": "proctor_mod", "short": "Proctor Mod.", "std": "INV E-142-22", "astm": "ASTM D1557-12(21)", "name": "Proctor Modificado"},
        {"key": "cbr", "short": "CBR Lab.", "std": "INV E-148-22", "astm": "ASTM D1883-21", "name": "CBR de Laboratorio"},
        {"key": "eq_arena", "short": "Eq. Arena", "std": "INV E-133-22", "astm": "ASTM D2419-22", "name": "Equivalente de Arena"},
        {"key": "desgaste_la", "short": "Desg. Ángeles", "std": "INV E-218-22", "astm": "ASTM C131-20", "name": "Desgaste Los Ángeles"},
        {"key": "caras_frac", "short": "Caras Frac.", "std": "INV E-227-22", "astm": "ASTM D5821-17", "name": "Caras Fracturadas"},
        {"key": "alarg_aplan", "short": "Alarg./Aplan.", "std": "INV E-230-22", "astm": "ASTM D4791-19", "name": "Alargamiento y Aplanamiento"},
        {"key": "gs", "short": "Grav. Esp. Gs", "std": "INV E-128-22", "astm": "ASTM D854-23", "name": "Gravedad Específica"},
    ],
}

SAMPLE_LEGEND = "Tipo Muestra: B = Bolsa  |  SS = Cuchara SPT  |  SH = Tubo Shelby  |  L = Lona  |  BL = Bloque Tallado  |  N = Nucleo Roca"


def decode_data_uri_image(uri: str | None) -> tuple[bytes, int, int] | None:
    if not uri or not isinstance(uri, str):
        return None
    raw_b64 = uri.split(",", 1)[1] if "," in uri else uri.strip()
    if len(raw_b64) < 32:
        return None
    try:
        raw = base64.b64decode(raw_b64)
        with Image.open(io.BytesIO(raw)) as im:
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[3])
            out = io.BytesIO()
            bg.save(out, format="PNG")
            return out.getvalue(), bg.width, bg.height
    except Exception:
        return None


def place_pdf_image_fit(pdf: FPDF, uri: str | None, x: float, y: float, max_w: float, max_h: float) -> bool:
    dec = decode_data_uri_image(uri)
    if not dec:
        return False
    raw, w, h = dec
    ratio = min(max_w / max(w, 1), max_h / max(h, 1))
    dw, dh = w * ratio, h * ratio
    pdf.image(io.BytesIO(raw), x=x + (max_w - dw) * 0.5, y=y + (max_h - dh) * 0.5, w=dw, h=dh)
    return True


def _safe(txt: Any) -> str:
    s = str(txt or "")
    for k, v in {"—": "-", "–": "-", "°": " deg", "·": "|", "µ": "u", "σ": "sigma", "φ": "phi", "τ": "tau", "γ": "gamma", "±": "+/-", "≥": ">=", "≤": "<="}.items():
        s = s.replace(k, v)
    return s.encode("latin-1", "replace").decode("latin-1")


def build_lab_order_pdf(order: dict[str, Any], cfg: dict[str, Any]) -> bytes:
    otype = order.get("order_type", "suelos")
    if otype not in LAB_TEST_CATALOG:
        otype = "suelos"
    cols = LAB_TEST_CATALOG[otype]
    items = order.get("items") or []

    pdf = FPDF(orientation="L", unit="mm", format="Letter")
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()
    m = 9.0
    pw = 279.4 - 2 * m
    pdf.set_draw_color(30, 41, 59)
    pdf.set_line_width(0.35)
    pdf.rect(m, m, pw, 215.9 - 2 * m)

    # Encabezado
    y = m
    h_hdr = 22.0
    w_l, w_r = 46.0, 56.0
    w_mid = pw - w_l - w_r
    pdf.rect(m, y, w_l, h_hdr)
    if not place_pdf_image_fit(pdf, cfg.get("logo_lab_b64"), m + 2, y + 2, w_l - 4, h_hdr - 4):
        pdf.set_xy(m + 2, y + 5)
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(20, 52, 82)
        pdf.multi_cell(w_l - 4, 3.8, _safe(cfg.get("lab_name", "BENCHLINE GEOLAB")), align="C")

    pdf.rect(m + w_l, y, w_mid, h_hdr)
    pdf.set_text_color(17, 24, 39)
    pdf.set_xy(m + w_l, y + 3.0)
    pdf.set_font("Helvetica", "B", 11.0)
    title_kind = "SUELOS Y GEOTECNIA" if otype == "suelos" else "PAVIMENTOS Y MATERIALES GRANULARES"
    pdf.cell(w_mid, 5.8, _safe(f"ORDEN DE ENSAYOS DE LABORATORIO - {title_kind}"), align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
    pdf.set_x(m + w_l)
    pdf.set_font("Helvetica", "", 7.8)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(w_mid, 4.4, _safe(cfg.get("lab_name", "")), align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
    pdf.set_x(m + w_l)
    pdf.set_font("Helvetica", "I", 7.0)
    pdf.cell(w_mid, 4.2, "Normativa vigente: INVIAS 2022 (INV E-22) y normas ASTM actualizadas", align="C")

    xr = m + w_l + w_mid
    pdf.rect(xr, y, w_r, h_hdr)
    has_cl = place_pdf_image_fit(pdf, cfg.get("logo_client_b64"), xr + 2, y + 1.5, w_r - 4, 9.0)
    pdf.set_text_color(17, 24, 39)
    pdf.set_xy(xr + 2, y + (11.2 if has_cl else 3.0))
    pdf.set_font("Helvetica", "B", 7.5)
    pdf.cell(w_r - 4, 4.0, _safe(f"ORDEN No.: {order.get('order_number', 'OE-001')}"), new_x=XPos.LEFT, new_y=YPos.NEXT)
    pdf.set_x(xr + 2)
    pdf.set_font("Helvetica", "", 7.1)
    pdf.cell(w_r - 4, 3.8, _safe(f"Fecha: {order.get('order_date', '')}  |  {cfg.get('format_rev', '')}"))

    y += h_hdr
    pdf.set_fill_color(241, 245, 249)
    for l1, v1, l2, v2 in [
        ("PROYECTO:", order.get("project_name", ""), "CLIENTE:", order.get("client") or cfg.get("client_name", "")),
        ("CONTRATO / REF.:", order.get("contract_ref") or cfg.get("contract_code", ""), "SOLICITANTE:", order.get("requester") or cfg.get("requested_by", "")),
        ("LABORATORIO:", order.get("lab_name") or cfg.get("lab_name", ""), "ASIGNACION / ENTREGA:", f"{order.get('date_assigned', '-')}  /  {order.get('date_delivery', '-')}"),
    ]:
        pdf.set_xy(m, y)
        pdf.set_font("Helvetica", "B", 7.0)
        pdf.cell(30, 5.2, _safe(l1), border=1, fill=True)
        pdf.set_font("Helvetica", "", 7.2)
        pdf.cell(106, 5.2, _safe(str(v1)[:68]), border=1)
        pdf.set_font("Helvetica", "B", 7.0)
        pdf.cell(34, 5.2, _safe(l2), border=1, fill=True)
        pdf.set_font("Helvetica", "", 7.2)
        pdf.cell(pw - 170, 5.2, _safe(str(v2)[:54]), border=1)
        y += 5.2

    y += 2.5
    w_fixed = 82.0
    fixed_hdrs = [("Sondeo /\nApique", 18.0), ("Muestra\nNo.", 16.0), ("Tipo", 10.0), ("Prof. De\n(m)", 13.0), ("Prof. A\n(m)", 13.0), ("SUCS", 12.0)]
    w_test = (pw - w_fixed) / len(cols)

    pdf.set_fill_color(20, 52, 82)
    pdf.set_text_color(255, 255, 255)
    cx = m
    for txt, wc in fixed_hdrs:
        pdf.rect(cx, y, wc, 15.5, style="FD")
        pdf.set_xy(cx, y + 3.2)
        pdf.set_font("Helvetica", "B", 6.6)
        pdf.multi_cell(wc, 3.5, _safe(txt), align="C")
        cx += wc
    for c in cols:
        pdf.rect(cx, y, w_test, 15.5, style="FD")
        pdf.set_xy(cx + 0.3, y + 1.8)
        pdf.set_font("Helvetica", "B", 6.0)
        pdf.multi_cell(w_test - 0.6, 3.1, _safe(c["short"]), align="C")
        pdf.set_xy(cx + 0.3, y + 9.6)
        pdf.set_font("Helvetica", "", 5.3)
        pdf.multi_cell(w_test - 0.6, 2.7, _safe(c["std"]), align="C")
        cx += w_test

    y += 15.5
    pdf.set_text_color(17, 24, 39)
    n_rows = min(max(len(items), 10), 16)
    totals = {c["key"]: 0 for c in cols}
    for i in range(n_rows):
        it = items[i] if i < len(items) else None
        fill = i % 2 == 1
        pdf.set_fill_color(248, 250, 252) if fill else pdf.set_fill_color(255, 255, 255)
        cx = m
        vals = [
            (it.get("borehole", "") if it else "", 18.0, "C"),
            (it.get("sample_code", "") if it else "", 16.0, "C"),
            (it.get("sample_type", "SS") if it else "", 10.0, "C"),
            (f"{float(it.get('depth_from_m', 0)):.2f}" if it else "", 13.0, "R"),
            (f"{float(it.get('depth_to_m', 0)):.2f}" if it else "", 13.0, "R"),
            (it.get("uscs", "") if it else "", 12.0, "C"),
        ]
        pdf.set_font("Helvetica", "", 7.1)
        for v, wc, al in vals:
            pdf.set_xy(cx, y)
            pdf.cell(wc, 5.6, _safe(v), border=1, align=al, fill=fill)
            cx += wc
        tmap = (it.get("tests") or {}) if it else {}
        for c in cols:
            ok = bool(tmap.get(c["key"]))
            if ok:
                totals[c["key"]] += 1
            pdf.set_xy(cx, y)
            pdf.set_font("Helvetica", "B", 7.8)
            pdf.set_text_color(13, 79, 67) if ok else pdf.set_text_color(148, 163, 184)
            pdf.cell(w_test, 5.6, "X" if ok else "", border=1, align="C", fill=fill)
            cx += w_test
        pdf.set_text_color(17, 24, 39)
        y += 5.6

    # Totales
    pdf.set_fill_color(226, 232, 240)
    pdf.set_font("Helvetica", "B", 7.2)
    pdf.set_xy(m, y)
    pdf.cell(w_fixed, 6.0, _safe(f"TOTAL ({len(items)} muestras | {sum(totals.values())} ensayos)"), border=1, align="R", fill=True)
    cx = m + w_fixed
    for c in cols:
        pdf.set_xy(cx, y)
        pdf.cell(w_test, 6.0, str(totals[c["key"]]), border=1, align="C", fill=True)
        cx += w_test
    y += 7.0

    pdf.set_xy(m + 1, y)
    pdf.set_font("Helvetica", "I", 6.7)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(pw - 2, 4.0, _safe(SAMPLE_LEGEND))

    pdf.set_xy(m, 215.9 - m - 36.0)
    pdf.set_text_color(17, 24, 39)
    pdf.set_font("Helvetica", "B", 7.0)
    pdf.cell(pw, 3.8, "OBSERVACIONES:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(m)
    pdf.set_font("Helvetica", "", 6.8)
    pdf.multi_cell(pw, 3.3, _safe(order.get("notes") or ""))

    sig_y = 215.9 - m - 21.0
    sw = pw / 3.0
    for idx_s, (lbl, nm, sg) in enumerate([
        ("SOLICITADO / ORDENADO POR", order.get("requester") or cfg.get("requested_by", ""), cfg.get("sig_operator_b64")),
        ("REVISADO / COORD. TECNICA", cfg.get("tech_reviewer_name", ""), cfg.get("sig_reviewer_b64")),
        ("RECIBIDO / APROBADO LAB.", order.get("assigned_to") or cfg.get("director_name", ""), cfg.get("sig_director_b64")),
    ]):
        sx = m + idx_s * sw
        pdf.rect(sx, sig_y, sw, 21.0)
        pdf.set_fill_color(241, 245, 249)
        pdf.set_xy(sx, sig_y)
        pdf.set_font("Helvetica", "B", 6.6)
        pdf.cell(sw, 4.2, lbl, border=1, align="C", fill=True)
        place_pdf_image_fit(pdf, sg, sx + 12, sig_y + 4.8, sw - 24, 10.0)
        pdf.set_xy(sx + 2, sig_y + 16.0)
        pdf.set_font("Helvetica", "", 6.8)
        pdf.cell(sw - 4, 4.0, _safe(str(nm)[:44]), align="C")

    return bytes(pdf.output())


def build_lab_order_xlsx(order: dict[str, Any], cfg: dict[str, Any]) -> bytes:
    otype = order.get("order_type", "suelos")
    if otype not in LAB_TEST_CATALOG:
        otype = "suelos"
    cols = LAB_TEST_CATALOG[otype]
    items = order.get("items") or []

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Orden_de_Ensayos"
    thin = Side(style="thin", color="475569")
    bdr = Border(left=thin, right=thin, top=thin, bottom=thin)
    hdr_fill = PatternFill("solid", fgColor="143452")
    sub_fill = PatternFill("solid", fgColor="E2E8F0")
    ok_fill = PatternFill("solid", fgColor="DCFCE7")

    total_cols = 6 + len(cols)
    last_ltr = get_column_letter(total_cols)
    ws.merge_cells("A1:C3")
    ws.merge_cells(f"D1:{get_column_letter(total_cols - 3)}2")
    ws.merge_cells(f"D3:{get_column_letter(total_cols - 3)}3")
    ws.merge_cells(f"{get_column_letter(total_cols - 2)}1:{last_ltr}1")
    ws.merge_cells(f"{get_column_letter(total_cols - 2)}2:{last_ltr}2")
    ws.merge_cells(f"{get_column_letter(total_cols - 2)}3:{last_ltr}3")

    ws["A1"] = cfg.get("lab_name", "BENCHLINE GEOLAB")
    ws["A1"].font = Font(bold=True, size=9.5, color="143452")
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    dec_l = decode_data_uri_image(cfg.get("logo_lab_b64"))
    if dec_l:
        im = XLImage(io.BytesIO(dec_l[0]))
        ratio = min(130 / max(dec_l[1], 1), 52 / max(dec_l[2], 1))
        im.width, im.height = dec_l[1] * ratio, dec_l[2] * ratio
        ws["A1"] = ""
        ws.add_image(im, "A1")

    title_kind = "SUELOS Y GEOTECNIA" if otype == "suelos" else "PAVIMENTOS Y MATERIALES"
    ws["D1"] = f"ORDEN DE ENSAYOS DE LABORATORIO — {title_kind}"
    ws["D1"].font = Font(bold=True, size=13, color="143452")
    ws["D1"].alignment = Alignment(horizontal="center", vertical="center")
    ws["D3"] = "Normativa vigente: Especificaciones INVIAS 2022 (INV E-22) y estándares ASTM"
    ws["D3"].font = Font(italic=True, size=9, color="475569")
    ws["D3"].alignment = Alignment(horizontal="center", vertical="center")

    c_ctrl = get_column_letter(total_cols - 2)
    ws[f"{c_ctrl}1"] = f"ORDEN No.: {order.get('order_number', 'OE-001')}"
    ws[f"{c_ctrl}2"] = f"FECHA: {order.get('order_date', '')}"
    ws[f"{c_ctrl}3"] = f"REF.: {order.get('contract_ref') or cfg.get('contract_code', '')}"
    for r_i in (1, 2, 3):
        ws[f"{c_ctrl}{r_i}"].font = Font(bold=(r_i == 1), size=9)
        ws[f"{c_ctrl}{r_i}"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[r_i].height = 19

    for r_i, l1, v1, l2, v2 in [
        (5, "PROYECTO:", order.get("project_name", ""), "CLIENTE:", order.get("client") or cfg.get("client_name", "")),
        (6, "SOLICITANTE:", order.get("requester") or cfg.get("requested_by", ""), "LABORATORIO:", order.get("lab_name") or cfg.get("lab_name", "")),
        (7, "ASIGNADO A:", order.get("assigned_to", ""), "ENTREGA ESTIMADA:", order.get("date_delivery", "")),
    ]:
        ws.merge_cells(f"A{r_i}:B{r_i}")
        ws.merge_cells(f"C{r_i}:I{r_i}")
        ws.merge_cells(f"J{r_i}:K{r_i}")
        ws.merge_cells(f"L{r_i}:{last_ltr}{r_i}")
        ws[f"A{r_i}"] = l1
        ws[f"A{r_i}"].font = Font(bold=True, size=9)
        ws[f"A{r_i}"].fill = sub_fill
        ws[f"C{r_i}"] = v1
        ws[f"J{r_i}"] = l2
        ws[f"J{r_i}"].font = Font(bold=True, size=9)
        ws[f"J{r_i}"].fill = sub_fill
        ws[f"L{r_i}"] = v2

    hdr_r = 9
    ws.row_dimensions[hdr_r].height = 38
    for ci, lbl in enumerate(["Sondeo / Apique", "Muestra", "Tipo", "Prof. De (m)", "Prof. A (m)", "SUCS"], start=1):
        c = ws.cell(row=hdr_r, column=ci, value=lbl)
        c.fill = hdr_fill
        c.font = Font(color="FFFFFF", bold=True, size=9)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = bdr
    for ci, col in enumerate(cols, start=7):
        c = ws.cell(row=hdr_r, column=ci, value=f"{col['short']}\n({col['std']})")
        c.fill = hdr_fill
        c.font = Font(color="FFFFFF", bold=True, size=8.5)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = bdr

    start_r = 10
    n_rows = max(len(items), 10)
    for i in range(n_rows):
        r = start_r + i
        it = items[i] if i < len(items) else None
        vals = [
            it.get("borehole", "") if it else "",
            it.get("sample_code", "") if it else "",
            it.get("sample_type", "SS") if it else "",
            float(it.get("depth_from_m", 0)) if it else None,
            float(it.get("depth_to_m", 0)) if it else None,
            it.get("uscs", "") if it else "",
        ]
        for ci, v in enumerate(vals, start=1):
            c = ws.cell(row=r, column=ci, value=v)
            c.alignment = Alignment(horizontal="right" if ci in (4, 5) else "center", vertical="center")
            if ci in (4, 5) and v is not None:
                c.number_format = "0.00"
            c.border = bdr
        tmap = (it.get("tests") or {}) if it else {}
        for ci, col in enumerate(cols, start=7):
            ok = bool(tmap.get(col["key"]))
            c = ws.cell(row=r, column=ci, value="X" if ok else "")
            c.font = Font(bold=True, color="0D4F43")
            c.alignment = Alignment(horizontal="center", vertical="center")
            if ok:
                c.fill = ok_fill
            c.border = bdr

    tot_r = start_r + n_rows
    ws.merge_cells(f"A{tot_r}:E{tot_r}")
    ws[f"A{tot_r}"] = "TOTAL ENSAYOS SOLICITADOS"
    ws[f"A{tot_r}"].font = Font(bold=True, size=9.5)
    ws[f"A{tot_r}"].alignment = Alignment(horizontal="right", vertical="center")
    ws[f"F{tot_r}"] = f"=SUM(G{tot_r}:{last_ltr}{tot_r})"
    ws[f"F{tot_r}"].font = Font(bold=True, color="0D4F43")
    ws[f"F{tot_r}"].alignment = Alignment(horizontal="center", vertical="center")
    for ci in range(1, 7):
        ws.cell(row=tot_r, column=ci).fill = sub_fill
        ws.cell(row=tot_r, column=ci).border = bdr
    for ci in range(7, total_cols + 1):
        cl = get_column_letter(ci)
        c = ws.cell(row=tot_r, column=ci, value=f'=COUNTIF({cl}{start_r}:{cl}{tot_r - 1},"X")')
        c.font = Font(bold=True, color="143452")
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.fill = sub_fill
        c.border = bdr

    for rr in list(range(1, 4)) + list(range(5, 8)):
        for cc in range(1, total_cols + 1):
            ws.cell(row=rr, column=cc).border = bdr

    for ci in range(1, total_cols + 1):
        ws.column_dimensions[get_column_letter(ci)].width = 12 if ci >= 7 else (14 if ci <= 2 else 10)
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_LETTER
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1

    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()
