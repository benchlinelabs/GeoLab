"""Motor de Resistencia al Corte y Relaciones de Fases:
- Corte Directo (ASTM D3080 / INV E-154-22)
- Triaxial CU/CD/UU (ASTM D4767 / INV E-153-22)
- Compresión Inconfinada qu / Su / E50 (ASTM D2166-16 / INV E-152-22)
- Relaciones Volumétricas y Gravimétricas de Fases (INV E-122/128/733-22)
"""

from __future__ import annotations

import math
from typing import Any


def solve_direct_shear(points: list[dict[str, float]]) -> dict[str, Any]:
    """Ajusta envolvente Mohr-Coulomb tau = c' + sigma'_n * tan(phi') por mínimos cuadrados."""
    pts = [(float(p.get("sigma_n_kpa") or 0.0), float(p.get("tau_peak_kpa") or 0.0)) for p in (points or []) if float(p.get("tau_peak_kpa") or 0.0) > 0]
    pts.sort(key=lambda item: item[0])
    if len(pts) < 2:
        return {"c_kpa": 0.0, "phi_deg": 0.0, "r2": 0.0, "points": [], "envelope": []}

    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    xm = sum(xs) / len(xs)
    ym = sum(ys) / len(ys)
    den = sum((x - xm) ** 2 for x in xs)
    slope = sum((x - xm) * (y - ym) for x, y in zip(xs, ys)) / den if den > 1e-12 else 0.0
    slope = max(0.0, slope)
    c_kpa = max(0.0, ym - slope * xm)
    phi_deg = math.degrees(math.atan(slope))

    ss_tot = sum((y - ym) ** 2 for y in ys)
    ss_res = sum((y - (c_kpa + slope * x)) ** 2 for x, y in zip(xs, ys))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-12 else 1.0

    xmax = max(xs) * 1.15
    envelope = [{"sigma_n_kpa": 0.0, "tau_kpa": round(c_kpa, 2)}, {"sigma_n_kpa": round(xmax, 2), "tau_kpa": round(c_kpa + slope * xmax, 2)}]
    return {
        "c_kpa": round(c_kpa, 2),
        "phi_deg": round(phi_deg, 2),
        "tan_phi": round(slope, 4),
        "r2": round(max(0.0, min(1.0, r2)), 4),
        "points": [{"sigma_n_kpa": round(x, 2), "tau_peak_kpa": round(y, 2)} for x, y in pts],
        "envelope": envelope,
    }


def solve_triaxial(stages: list[dict[str, float]], test_type: str = "CU") -> dict[str, Any]:
    """Resuelve envolvente efectiva (c', phi') mediante espacio p'-q y círculos de Mohr."""
    circles: list[dict[str, float]] = []
    pq_pts: list[tuple[float, float]] = []
    for st in stages or []:
        s3_tot = float(st.get("sigma3_kpa") or 0.0)
        q_dev = float(st.get("deviator_kpa") or 0.0)
        u_f = float(st.get("u_failure_kpa") or 0.0)
        s3_eff = max(0.5, s3_tot - u_f)
        s1_eff = s3_eff + max(1.0, q_dev)
        p_eff = 0.5 * (s1_eff + s3_eff)
        q_half = 0.5 * (s1_eff - s3_eff)
        pq_pts.append((p_eff, q_half))
        circles.append({
            "sigma3_eff_kpa": round(s3_eff, 2),
            "sigma1_eff_kpa": round(s1_eff, 2),
            "center_kpa": round(p_eff, 2),
            "radius_kpa": round(q_half, 2),
            "u_failure_kpa": round(u_f, 2),
        })

    if len(pq_pts) < 2:
        return {"test_type": test_type, "c_eff_kpa": 0.0, "phi_eff_deg": 0.0, "r2": 0.0, "circles": circles}

    xs = [p[0] for p in pq_pts]
    ys = [p[1] for p in pq_pts]
    xm = sum(xs) / len(xs)
    ym = sum(ys) / len(ys)
    den = sum((x - xm) ** 2 for x in xs)
    sin_phi = max(0.0, min(0.95, sum((x - xm) * (y - ym) for x, y in zip(xs, ys)) / den)) if den > 1e-12 else 0.0
    a_int = max(0.0, ym - sin_phi * xm)
    phi_rad = math.asin(sin_phi)
    c_eff = a_int / max(math.cos(phi_rad), 0.1)

    ss_tot = sum((y - ym) ** 2 for y in ys)
    ss_res = sum((y - (a_int + sin_phi * x)) ** 2 for x, y in zip(xs, ys))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-12 else 1.0

    return {
        "test_type": test_type,
        "c_eff_kpa": round(c_eff, 2),
        "phi_eff_deg": round(math.degrees(phi_rad), 2),
        "r2": round(max(0.0, min(1.0, r2)), 4),
        "circles": circles,
    }


def solve_ucs(points: list[dict[str, float]] | None) -> dict[str, Any]:
    """Calcula Compresión Inconfinada (INV E-152-22 / ASTM D2166-16): qu, Su, ε_falla y módulo secante E50."""
    pts = [
        (float(p.get("strain_pct") or 0.0), float(p.get("stress_kpa") or 0.0))
        for p in (points or [])
        if p.get("strain_pct") is not None and p.get("stress_kpa") is not None
    ]
    pts.sort(key=lambda item: item[0])
    if len(pts) < 2 or max(y for _, y in pts) <= 0.0:
        return {
            "has_data": False,
            "qu_kpa": 0.0,
            "su_kpa": 0.0,
            "eps_fail_pct": 0.0,
            "e50_mpa": 0.0,
            "consistency": "No ensayado / Granular",
            "points": [],
        }

    peak_idx = max(range(len(pts)), key=lambda i: pts[i][1])
    eps_fail, qu = pts[peak_idx]
    su = 0.5 * qu

    # Módulo secante E50 al 50% de qu sobre la rama ascendente
    half_q = 0.5 * qu
    eps_50 = None
    asc = pts[: peak_idx + 1]
    for i in range(1, len(asc)):
        e0, s0 = asc[i - 1]
        e1, s1 = asc[i]
        if s0 <= half_q <= s1 and s1 > s0:
            frac = (half_q - s0) / (s1 - s0)
            eps_50 = e0 + frac * (e1 - e0)
            break
    if eps_50 is None:
        eps_50 = max(0.2, 0.5 * eps_fail)
    e50_mpa = (half_q / max(eps_50 / 100.0, 1e-4)) / 1000.0

    if qu < 25.0:
        cons = "Muy blanda"
    elif qu < 50.0:
        cons = "Blanda"
    elif qu < 100.0:
        cons = "Media"
    elif qu < 200.0:
        cons = "Firme"
    elif qu < 400.0:
        cons = "Muy firme"
    else:
        cons = "Dura"

    return {
        "has_data": True,
        "qu_kpa": round(qu, 2),
        "su_kpa": round(su, 2),
        "eps_fail_pct": round(eps_fail, 2),
        "e50_mpa": round(e50_mpa, 2),
        "consistency": cons,
        "points": [{"strain_pct": round(x, 2), "stress_kpa": round(y, 2)} for x, y in pts],
    }


def solve_phase_relations(
    wn_pct: float | None,
    gs: float | None,
    gamma_nat_kn_m3: float | None,
) -> dict[str, Any]:
    """Calcula relaciones volumétricas y gravimétricas de fases (INV E-122 / E-128 / E-733-22)."""
    w = max(0.0, float(wn_pct or 0.0)) / 100.0
    gs_v = max(2.0, min(3.2, float(gs or 2.67)))
    g_nat = float(gamma_nat_kn_m3 or 0.0)
    if g_nat <= 0.0:
        # Estimación consistente saturada/parcial si no se suministró peso unitario
        g_nat = round((gs_v * 9.81 * (1.0 + w)) / max(1.0 + w * gs_v / 0.92, 1.05), 2)
    g_d = g_nat / (1.0 + w)
    e0 = max(0.05, (gs_v * 9.81 / max(g_d, 5.0)) - 1.0)
    n_pct = 100.0 * e0 / (1.0 + e0)
    sr_pct = min(100.0, max(0.0, (w * gs_v / e0) * 100.0))
    return {
        "gamma_nat_kn_m3": round(g_nat, 2),
        "gamma_d_kn_m3": round(g_d, 2),
        "void_ratio_e": round(e0, 3),
        "porosity_n_pct": round(n_pct, 1),
        "saturation_sr_pct": round(sr_pct, 1),
    }
