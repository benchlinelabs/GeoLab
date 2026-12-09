"""Servidor FastAPI de Benchline GeoLab v1.0.0."""

from __future__ import annotations

import json
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from geolab import __version__
from geolab.config import STATIC_DIR
from geolab.db.database import GeoLabDatabase, SAMPLE_PRESETS
from geolab.engine.classification import classify_uscs_aashto, solve_atterberg
from geolab.engine.compaction import solve_cbr, solve_proctor
from geolab.engine.consolidation import solve_consolidation
from geolab.engine.strength import solve_direct_shear, solve_triaxial
from geolab.exports.reports import build_lab_pdf, build_lab_xlsx, build_slope_material_export


def analyze_sample_full(sample: dict[str, Any]) -> dict[str, Any]:
    att = solve_atterberg(sample.get("ll_points") or [], sample.get("pl_values") or [], sample.get("wn_pct"))
    cl = classify_uscs_aashto(sample.get("sieves") or [], att)
    pr = solve_proctor(sample.get("proctor_points") or [], float(sample.get("gs") or 2.68), str(sample.get("proctor_method") or "Modificado (INV E-142)"))
    cbr = solve_cbr(sample.get("cbr_specimens") or [], pr["gamma_d_max_kn_m3"])
    ds = solve_direct_shear(sample.get("direct_shear") or [])
    tx = solve_triaxial(sample.get("triaxial_stages") or [], str(sample.get("triaxial_type") or "CU"))
    con_cfg = sample.get("consolidation") or {}
    con = solve_consolidation(
        con_cfg.get("loads") or [],
        con_cfg.get("unloads") or [],
        float(con_cfg.get("sigma_v0_kpa") or 80.0),
        float(con_cfg.get("hdr_mm") or 10.0),
        float(con_cfg.get("t50_min") or 12.0),
    )
    return {
        "classification": cl,
        "proctor": pr,
        "cbr": cbr,
        "direct_shear": ds,
        "triaxial": tx,
        "consolidation": con,
    }


def create_app(db_path: Any = None) -> FastAPI:
    app = FastAPI(title="Benchline GeoLab API", version=__version__)
    db = GeoLabDatabase(db_path)

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def index():
        idx = STATIC_DIR / "index.html"
        if not idx.exists():
            raise HTTPException(status_code=404, detail="Interfaz GeoLab no encontrada.")
        return FileResponse(idx)

    @app.get("/api/health")
    def health():
        return {"status": "ok", "app": "GeoLab", "version": __version__, "samples_count": db.count_samples()}

    @app.get("/api/samples")
    def list_samples():
        return {"samples": db.list_samples()}

    @app.get("/api/samples/{sid}")
    def get_sample(sid: int):
        s = db.get_sample(sid)
        if not s:
            raise HTTPException(status_code=404, detail="Muestra no encontrada.")
        return s

    @app.post("/api/samples/preset/{key}")
    def load_preset(key: str):
        fn = SAMPLE_PRESETS.get(key.lower())
        if not fn:
            raise HTTPException(status_code=404, detail=f"Muestra de referencia no encontrada: {key}")
        sid = db.save_sample(fn())
        return {"id": sid, "sample": db.get_sample(sid), "samples": db.list_samples()}

    @app.put("/api/samples/{sid}")
    def update_sample(sid: int, payload: dict[str, Any]):
        if not db.get_sample(sid):
            raise HTTPException(status_code=404, detail="Muestra no encontrada.")
        db.save_sample(payload, sid=sid)
        return {"id": sid, "sample": db.get_sample(sid), "samples": db.list_samples()}

    @app.post("/api/samples/{sid}/analyze")
    def analyze_sample(sid: int):
        s = db.get_sample(sid)
        if not s:
            raise HTTPException(status_code=404, detail="Muestra no encontrada.")
        return analyze_sample_full(s)

    @app.get("/api/samples/{sid}/export/{fmt}")
    def export_sample(sid: int, fmt: str):
        s = db.get_sample(sid)
        if not s:
            raise HTTPException(status_code=404, detail="Muestra no encontrada.")
        res = analyze_sample_full(s)
        f = fmt.lower()
        if f == "pdf":
            return Response(build_lab_pdf(s, res), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="Informe_GeoLab_{sid}.pdf"'})
        if f == "xlsx":
            return Response(build_lab_xlsx(s, res), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="Ensayos_GeoLab_{sid}.xlsx"'})
        if f == "slope-material":
            mat = json.dumps(build_slope_material_export(s, res), ensure_ascii=False, indent=2)
            return Response(mat.encode("utf-8"), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="Material_Slope_{sid}.json"'})
        if f == "geolab":
            blob = json.dumps({"sample": s, "results": res}, ensure_ascii=False, indent=2)
            return Response(blob.encode("utf-8"), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="Muestra_{sid}.geolab"'})
        raise HTTPException(status_code=400, detail=f"Formato no soportado: {fmt}")

    return app
