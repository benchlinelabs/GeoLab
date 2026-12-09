"""Motor normativo de Granulometría (INV E-123 / ASTM D422), Límites de Atterberg (ASTM D4318) y Clasificación USCS / AASHTO."""

from __future__ import annotations

import math
from typing import Any


def _interp_d_size(sieves: list[dict[str, float]], target_pct: float) -> float | None:
    """Interpolación semilogarítmica del diámetro efectivo Dx (mm) para un % pasa objetivo."""
    pts = sorted(
        [(float(s["mm"]), float(s["pct_pass"])) for s in sieves if float(s.get("mm") or 0) > 0],
        key=lambda item: item[0],
    )
    if len(pts) < 2:
        return None
    for i in range(len(pts) - 1):
        d1, p1 = pts[i]
        d2, p2 = pts[i + 1]
        if (p1 <= target_pct <= p2) or (p2 <= target_pct <= p1):
            if abs(p2 - p1) < 1e-9:
                return round(d1, 4)
            t = (target_pct - p1) / (p2 - p1)
            log_d = math.log10(d1) + t * (math.log10(d2) - math.log10(d1))
            return round(10.0 ** log_d, 4)
    return None


def _pct_passing_at(sieves: list[dict[str, float]], mm_target: float) -> float:
    pts = sorted(
        [(float(s["mm"]), float(s["pct_pass"])) for s in sieves if float(s.get("mm") or 0) > 0],
        key=lambda item: item[0],
    )
    if not pts:
        return 0.0
    if mm_target <= pts[0][0]:
        return pts[0][1]
    if mm_target >= pts[-1][0]:
        return pts[-1][1]
    for i in range(len(pts) - 1):
        d1, p1 = pts[i]
        d2, p2 = pts[i + 1]
        if d1 <= mm_target <= d2:
            t = (math.log10(mm_target) - math.log10(d1)) / max(math.log10(d2) - math.log10(d1), 1e-9)
            return p1 + t * (p2 - p1)
    return pts[-1][1]


def solve_atterberg(ll_points: list[dict[str, float]], pl_values: list[float], wn_pct: float | None = None) -> dict[str, Any]:
    """Ajusta curva semilogarítmica de Casagrande (LL a N=25 golpes), LP, IP e índice de liquidez."""
    pts = [(float(p["blows"]), float(p["w_pct"])) for p in (ll_points or []) if float(p.get("blows") or 0) > 0]
    if len(pts) >= 2:
        xs = [math.log10(b) for b, _ in pts]
        ys = [w for _, w in pts]
        xm = sum(xs) / len(xs)
        ym = sum(ys) / len(ys)
        den = sum((x - xm) ** 2 for x in xs)
        slope = sum((x - xm) * (y - ym) for x, y in zip(xs, ys)) / den if den > 1e-12 else 0.0
        intercept = ym - slope * xm
        ll = max(0.0, intercept + slope * math.log10(25.0))
        ss_tot = sum((y - ym) ** 2 for y in ys)
        ss_res = sum((y - (intercept + slope * x)) ** 2 for x, y in zip(xs, ys))
        r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-12 else 1.0
    elif len(pts) == 1:
        b0, w0 = pts[0]
        ll = w0 * ((b0 / 25.0) ** 0.121)
        slope, intercept, r2 = 0.0, ll, 1.0
    else:
        ll, slope, intercept, r2 = 0.0, 0.0, 0.0, 0.0

    pl_clean = [float(v) for v in (pl_values or []) if float(v) > 0]
    pl = sum(pl_clean) / len(pl_clean) if pl_clean else 0.0
    pi = max(0.0, ll - pl) if (ll > 0 and pl > 0) else 0.0
    non_plastic = ll <= 0.1 or pl <= 0.1 or pi < 0.5
    li = ((float(wn_pct) - pl) / pi) if (wn_pct is not None and not non_plastic and pi > 0.5) else None
    a_line = max(0.0, 0.73 * (ll - 20.0)) if ll > 20.0 else 0.0
    u_line = max(0.0, 0.90 * (ll - 8.0)) if ll > 8.0 else 0.0

    return {
        "ll_pct": round(ll, 2),
        "pl_pct": round(pl, 2),
        "pi_pct": round(pi, 2),
        "non_plastic": non_plastic,
        "wn_pct": round(float(wn_pct), 2) if wn_pct is not None else None,
        "liquidity_index": round(li, 3) if li is not None else None,
        "a_line_at_ll": round(a_line, 2),
        "u_line_at_ll": round(u_line, 2),
        "flow_slope": round(slope, 3),
        "flow_intercept": round(intercept, 3),
        "r2": round(max(0.0, min(1.0, r2)), 4),
    }


def classify_uscs_aashto(sieves: list[dict[str, float]], att: dict[str, Any]) -> dict[str, Any]:
    """Ejecuta clasificación dual completa USCS (ASTM D2487) y AASHTO M 145 con Índice de Grupo IG."""
    p200 = round(_pct_passing_at(sieves, 0.075), 2)
    p40 = round(_pct_passing_at(sieves, 0.425), 2)
    p10 = round(_pct_passing_at(sieves, 2.000), 2)
    p4 = round(_pct_passing_at(sieves, 4.750), 2)

    gravel_pct = round(max(0.0, 100.0 - p4), 2)
    sand_pct = round(max(0.0, p4 - p200), 2)
    fines_pct = round(max(0.0, p200), 2)

    d10 = _interp_d_size(sieves, 10.0)
    d30 = _interp_d_size(sieves, 30.0)
    d60 = _interp_d_size(sieves, 60.0)
    cu = round(d60 / d10, 2) if (d10 and d60 and d10 > 0) else None
    cc = round((d30 * d30) / (d10 * d60), 2) if (d10 and d30 and d60 and d10 * d60 > 0) else None

    ll = float(att.get("ll_pct") or 0.0)
    pi = float(att.get("pi_pct") or 0.0)
    np_flag = bool(att.get("non_plastic"))
    a_line = 0.73 * (ll - 20.0)

    # Clasificación USCS (ASTM D2487)
    def _fine_symbol() -> str:
        if np_flag:
            return "ML"
        if ll < 50.0:
            if pi > 7.0 and pi >= a_line:
                return "CL"
            if 4.0 <= pi <= 7.0 and pi >= a_line:
                return "CL-ML"
            return "ML"
        return "CH" if pi >= a_line else "MH"

    if fines_pct >= 50.0:
        uscs = _fine_symbol()
    else:
        is_gravel = gravel_pct > sand_pct
        base = "G" if is_gravel else "S"
        well_graded = (
            (cu is not None and cc is not None and 1.0 <= cc <= 3.0 and (cu >= 4.0 if is_gravel else cu >= 6.0))
        )
        grad = "W" if well_graded else "P"
        fine_type = "C" if (not np_flag and pi > 7.0 and pi >= a_line) else "M"
        if fines_pct < 5.0:
            uscs = f"{base}{grad}"
        elif fines_pct <= 12.0:
            uscs = f"{base}{grad}-{base}{fine_type}"
        else:
            if not np_flag and 4.0 <= pi <= 7.0 and pi >= a_line:
                uscs = f"{base}C-{base}M"
            else:
                uscs = f"{base}{fine_type}"

    uscs_names = {
        "GW": "Grava bien gradada",
        "GP": "Grava mal gradada",
        "GM": "Grava limosa",
        "GC": "Grava arcillosa",
        "GW-GM": "Grava bien gradada con limo",
        "GW-GC": "Grava bien gradada con arcilla",
        "GP-GM": "Grava mal gradada con limo",
        "GP-GC": "Grava mal gradada con arcilla",
        "GC-GM": "Grava limo-arcillosa",
        "SW": "Arena bien gradada",
        "SP": "Arena mal gradada",
        "SM": "Arena limosa",
        "SC": "Arena arcillosa",
        "SW-SM": "Arena bien gradada con limo",
        "SW-SC": "Arena bien gradada con arcilla",
        "SP-SM": "Arena mal gradada con limo",
        "SP-SC": "Arena mal gradada con arcilla",
        "SC-SM": "Arena limo-arcillosa",
        "ML": "Limo de baja plasticidad",
        "CL": "Arcilla de baja plasticidad",
        "CL-ML": "Arcilla limosa de baja plasticidad",
        "MH": "Limo elástico de alta plasticidad",
        "CH": "Arcilla grasa de alta plasticidad",
    }

    # Clasificación AASHTO M 145 + Índice de Grupo (IG)
    if p200 <= 35.0:
        if p10 <= 50.0 and p40 <= 30.0 and p200 <= 15.0 and pi <= 6.0:
            aashto = "A-1-a"
        elif p40 <= 50.0 and p200 <= 25.0 and pi <= 6.0:
            aashto = "A-1-b"
        elif p40 >= 51.0 and p200 <= 10.0 and np_flag:
            aashto = "A-3"
        elif ll <= 40.0 and pi <= 10.0:
            aashto = "A-2-4"
        elif ll >= 41.0 and pi <= 10.0:
            aashto = "A-2-5"
        elif ll <= 40.0 and pi >= 11.0:
            aashto = "A-2-6"
        else:
            aashto = "A-2-7"
    else:
        if ll <= 40.0 and pi <= 10.0:
            aashto = "A-4"
        elif ll >= 41.0 and pi <= 10.0:
            aashto = "A-5"
        elif ll <= 40.0 and pi >= 11.0:
            aashto = "A-6"
        else:
            aashto = "A-7-5" if pi <= (ll - 30.0) else "A-7-6"

    if aashto in ("A-2-6", "A-2-7"):
        ig_raw = 0.01 * (p200 - 15.0) * (pi - 10.0)
    elif aashto in ("A-1-a", "A-1-b", "A-3", "A-2-4", "A-2-5"):
        ig_raw = 0.0
    else:
        ig_raw = (p200 - 35.0) * (0.2 + 0.005 * (ll - 40.0)) + 0.01 * (p200 - 15.0) * (pi - 10.0)
    ig = max(0, int(round(ig_raw)))

    subgrade_rating = (
        "Excelente a bueno (subrasante granular)"
        if aashto.startswith(("A-1", "A-2", "A-3"))
        else "Regular a pobre (subrasante fina — verificar CBR / mejoramiento)"
    )

    return {
        "uscs": uscs,
        "uscs_name": uscs_names.get(uscs, uscs),
        "aashto": f"{aashto} ({ig})",
        "aashto_group": aashto,
        "group_index": ig,
        "subgrade_rating": subgrade_rating,
        "gravel_pct": gravel_pct,
        "sand_pct": sand_pct,
        "fines_pct": fines_pct,
        "p4": p4,
        "p10": p10,
        "p40": p40,
        "p200": p200,
        "d10_mm": d10,
        "d30_mm": d30,
        "d60_mm": d60,
        "cu": cu,
        "cc": cc,
        "atterberg": att,
    }
