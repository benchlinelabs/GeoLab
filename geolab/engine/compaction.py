"""Motor de Compactación Proctor Estándar/Modificado (INV E-141/142) y CBR (INV E-148 / ASTM D1883)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np


def solve_proctor(points: list[dict[str, float]], gs: float = 2.68, method: str = "Modificado (INV E-142)") -> dict[str, Any]:
    """Ajusta curva de compactación Proctor, determina w_opt, gamma_d_max y curva de Cero Vacíos de Aire (Sr=100%)."""
    clean: list[dict[str, float]] = []
    for p in points or []:
        w = float(p.get("w_pct") or 0.0)
        gd = p.get("gamma_d_kn_m3")
        if gd is None:
            gh = float(p.get("gamma_h_kn_m3") or 0.0)
            gd = gh / (1.0 + w / 100.0) if gh > 0 else 0.0
        else:
            gd = float(gd)
            gh = gd * (1.0 + w / 100.0)
        if w > 0 and gd > 0:
            clean.append({"w_pct": round(w, 2), "gamma_h_kn_m3": round(gh, 2), "gamma_d_kn_m3": round(gd, 3), "rho_d_g_cm3": round(gd / 9.81, 3)})

    clean.sort(key=lambda item: item["w_pct"])
    if len(clean) < 3:
        return {"method": method, "gs": gs, "points": clean, "w_opt_pct": 0.0, "gamma_d_max_kn_m3": 0.0, "rho_d_max_g_cm3": 0.0, "curve": [], "zav_curve": []}

    xs = np.array([c["w_pct"] for c in clean], dtype=float)
    ys = np.array([c["gamma_d_kn_m3"] for c in clean], dtype=float)
    deg = 3 if len(clean) >= 5 else 2
    coeffs = np.polyfit(xs, ys, deg)
    poly = np.poly1d(coeffs)

    w_grid = np.linspace(float(xs.min()) - 0.5, float(xs.max()) + 0.5, 60)
    y_grid = poly(w_grid)
    idx_max = int(np.argmax(y_grid))
    w_opt = float(w_grid[idx_max])
    gd_max = float(y_grid[idx_max])

    # Curva ZAV (Sr = 100%): gamma_d = (Gs * gamma_w) / (1 + w * Gs / 100)
    zav_curve = [
        {"w_pct": round(float(wv), 2), "gamma_d_kn_m3": round((gs * 9.81) / (1.0 + (float(wv) / 100.0) * gs), 3)}
        for wv in w_grid
    ]
    curve = [{"w_pct": round(float(wv), 2), "gamma_d_kn_m3": round(float(yv), 3)} for wv, yv in zip(w_grid, y_grid)]

    return {
        "method": method,
        "gs": round(float(gs), 3),
        "points": clean,
        "w_opt_pct": round(w_opt, 2),
        "gamma_d_max_kn_m3": round(gd_max, 3),
        "rho_d_max_g_cm3": round(gd_max / 9.81, 3),
        "gamma_95_kn_m3": round(0.95 * gd_max, 3),
        "gamma_98_kn_m3": round(0.98 * gd_max, 3),
        "curve": curve,
        "zav_curve": zav_curve,
    }


def solve_cbr(specimens: list[dict[str, float]], gamma_d_max: float) -> dict[str, Any]:
    """Evalúa especímenes CBR (12 / 25 / 56 golpes), determina CBR al 95% y 98% de compactación y Módulo Resiliente Mr."""
    rows: list[dict[str, float]] = []
    for sp in specimens or []:
        blows = int(sp.get("blows") or 25)
        gd = float(sp.get("gamma_d_kn_m3") or 0.0)
        s01 = float(sp.get("stress_01_mpa") or 0.0)
        s02 = float(sp.get("stress_02_mpa") or 0.0)
        cbr01 = (s01 / 6.9) * 100.0
        cbr02 = (s02 / 10.3) * 100.0
        cbr_val = max(cbr01, cbr02)
        comp_pct = (gd / gamma_d_max * 100.0) if gamma_d_max > 0 else 0.0
        rows.append({
            "blows": blows,
            "gamma_d_kn_m3": round(gd, 3),
            "compaction_pct": round(comp_pct, 1),
            "cbr_01_pct": round(cbr01, 1),
            "cbr_02_pct": round(cbr02, 1),
            "cbr_pct": round(cbr_val, 1),
            "swell_pct": round(float(sp.get("swell_pct") or 0.0), 2),
        })

    rows.sort(key=lambda r: r["gamma_d_kn_m3"])
    def _interp_cbr(target_gd: float) -> float:
        if not rows:
            return 0.0
        if len(rows) == 1:
            return rows[0]["cbr_pct"]
        xs = np.array([r["gamma_d_kn_m3"] for r in rows], dtype=float)
        ys = np.array([r["cbr_pct"] for r in rows], dtype=float)
        return float(max(0.5, np.interp(target_gd, xs, ys)))

    cbr_95 = round(_interp_cbr(0.95 * gamma_d_max), 1) if gamma_d_max > 0 else 0.0
    cbr_98 = round(_interp_cbr(0.98 * gamma_d_max), 1) if gamma_d_max > 0 else 0.0
    # Correlación MEPDG / AASHTO 1993: Mr (MPa) = 17.6 * CBR^0.64 (válida 2 <= CBR <= 80)
    mr_95_mpa = round(17.6 * (max(cbr_95, 1.0) ** 0.64), 1) if cbr_95 > 0 else 0.0

    return {
        "specimens": rows,
        "cbr_95_pct": cbr_95,
        "cbr_98_pct": cbr_98,
        "mr_95_mpa": mr_95_mpa,
    }
