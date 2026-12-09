"""Motor de Consolidación Unidimensional 1D (ASTM D2435 / INV E-151): Cc, Cr, sigma'_p (Casagrande), OCR y Cv."""

from __future__ import annotations

import math
from typing import Any


def solve_consolidation(
    load_steps: list[dict[str, float]],
    unload_steps: list[dict[str, float]] | None = None,
    sigma_v0_kpa: float = 80.0,
    hdr_mm: float = 10.0,
    t50_min: float = 12.0,
) -> dict[str, Any]:
    """Determina Cc, Cr, esfuerzo de preconsolidación sigma'_p (Casagrande), OCR y Cv."""
    loads = sorted(
        [(float(s.get("sigma_kpa") or 0.0), float(s.get("e") or 0.0)) for s in (load_steps or []) if float(s.get("sigma_kpa") or 0.0) > 0],
        key=lambda item: item[0],
    )
    if len(loads) < 3:
        return {"cc": 0.0, "cr": 0.0, "sigma_p_kpa": 0.0, "ocr": 1.0, "cv_cm2_s": 0.0, "loads": [], "unloads": []}

    # Pendiente en el tramo virgen (últimos 2–3 escalones de mayor carga)
    s_a, e_a = loads[-2]
    s_b, e_b = loads[-1]
    cc = abs((e_a - e_b) / max(math.log10(s_b / s_a), 1e-6))

    # Índice de recompresión Cr desde rama de descarga si existe, o tramo inicial
    unloads = sorted(
        [(float(s.get("sigma_kpa") or 0.0), float(s.get("e") or 0.0)) for s in (unload_steps or []) if float(s.get("sigma_kpa") or 0.0) > 0],
        key=lambda item: item[0],
    )
    if len(unloads) >= 2:
        cr = abs((unloads[0][1] - unloads[-1][1]) / max(math.log10(unloads[-1][0] / unloads[0][0]), 1e-6))
    else:
        cr = abs((loads[0][1] - loads[1][1]) / max(math.log10(loads[1][0] / loads[0][0]), 1e-6))

    # Detección de punto de máxima curvatura (Casagrande) en coordenadas (log10(sigma), e)
    log_s = [math.log10(s) for s, _ in loads]
    es = [e for _, e in loads]
    best_i = 1
    best_curv = -1.0
    for i in range(1, len(loads) - 1):
        m1 = (es[i] - es[i - 1]) / max(log_s[i] - log_s[i - 1], 1e-6)
        m2 = (es[i + 1] - es[i]) / max(log_s[i + 1] - log_s[i], 1e-6)
        curv = abs(m2 - m1)
        if curv > best_curv:
            best_curv = curv
            best_i = i

    # Bisectriz de Casagrande en el punto de máxima curvatura (horizontal vs tangente local) intersectada con línea virgen
    x_c, y_c = log_s[best_i], es[best_i]
    m_tan = (es[best_i + 1] - es[best_i - 1]) / max(log_s[best_i + 1] - log_s[best_i - 1], 1e-6)
    ang_tan = math.atan(m_tan)
    m_bis = math.tan(0.5 * ang_tan)
    # Línea virgen: y = e_b - cc * (x - log_s[-1])
    x_v, y_v = log_s[-1], es[-1]
    denom = m_bis + cc
    if abs(denom) > 1e-6:
        x_p = (y_v + cc * x_v - y_c + m_bis * x_c) / denom
        x_p = max(log_s[0], min(log_s[-1], x_p))
        sigma_p = 10.0 ** x_p
    else:
        sigma_p = loads[best_i][0]

    ocr = sigma_p / max(float(sigma_v0_kpa), 1.0)
    # Coeficiente de consolidación Cv = 0.197 * Hdr^2 / t50 (cm^2/s)
    hdr_cm = float(hdr_mm) / 10.0
    cv_cm2_s = (0.197 * hdr_cm * hdr_cm) / max(float(t50_min) * 60.0, 1.0)
    cv_m2_yr = cv_cm2_s * 3.1536e3

    status = (
        "Sobreconsolidado (OCR > 1.2)"
        if ocr > 1.2
        else "Normalmente consolidado (0.8 ≤ OCR ≤ 1.2)"
        if ocr >= 0.8
        else "Subconsolidado (OCR < 0.8)"
    )

    return {
        "cc": round(cc, 4),
        "cr": round(cr, 4),
        "cr_over_cc": round(cr / max(cc, 1e-6), 3),
        "sigma_p_kpa": round(sigma_p, 1),
        "sigma_v0_kpa": round(float(sigma_v0_kpa), 1),
        "ocr": round(ocr, 2),
        "state": status,
        "cv_cm2_s": round(cv_cm2_s, 6),
        "cv_m2_yr": round(cv_m2_yr, 2),
        "e0": round(loads[0][1], 3),
        "loads": [{"sigma_kpa": s, "e": e} for s, e in loads],
        "unloads": [{"sigma_kpa": s, "e": e} for s, e in unloads],
    }
