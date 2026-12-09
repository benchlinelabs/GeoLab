"""Motor de Resistencia al Corte: Corte Directo (ASTM D3080 / INV E-154) y Triaxial CU/CD/UU (ASTM D4767)."""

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
