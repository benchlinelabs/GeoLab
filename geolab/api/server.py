"""Servidor FastAPI de Benchline GeoLab v1.3.0 (ensayos INV E-22 / ASTM, UCS, fases, resumen general, ISO 17025 / SGI y órdenes)."""

from __future__ import annotations

import json
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from geolab import __version__
from geolab.config import STATIC_DIR
from geolab.db.database import GeoLabDatabase, SAMPLE_PRESETS, bogota_clay_sample, invias_subbase_sample
from geolab.engine.classification import classify_uscs_aashto, solve_atterberg
from geolab.engine.compaction import solve_cbr, solve_proctor
from geolab.engine.consolidation import solve_consolidation
from geolab.engine.strength import solve_direct_shear, solve_phase_relations, solve_triaxial, solve_ucs
from geolab.exports.lab_orders import LAB_TEST_CATALOG, build_lab_order_pdf, build_lab_order_xlsx
from geolab.exports.reports import (
    build_campaign_summary_pdf,
    build_campaign_summary_xlsx,
    build_lab_pdf,
    build_lab_xlsx,
    build_slope_material_export,
)


def analyze_sample_full(sample: dict[str, Any]) -> dict[str, Any]:
    att = solve_atterberg(sample.get("ll_points") or [], sample.get("pl_values") or [], sample.get("wn_pct"))
    cl = classify_uscs_aashto(sample.get("sieves") or [], att)
    pr = solve_proctor(sample.get("proctor_points") or [], float(sample.get("gs") or 2.68), str(sample.get("proctor_method") or "Modificado (INV E-142-22)"))
    cbr = solve_cbr(sample.get("cbr_specimens") or [], pr["gamma_d_max_kn_m3"])
    ds = solve_direct_shear(sample.get("direct_shear") or [])
    tx = solve_triaxial(sample.get("triaxial_stages") or [], str(sample.get("triaxial_type") or "CU"))
    ucs = solve_ucs(sample.get("ucs_points") or [])
    phases = solve_phase_relations(sample.get("wn_pct"), sample.get("gs"), sample.get("gamma_nat_kn_m3"))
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
        "phases": phases,
        "proctor": pr,
        "cbr": cbr,
        "ucs": ucs,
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
        return {
            "status": "ok",
            "app": "GeoLab",
            "version": __version__,
            "samples_count": db.count_samples(),
            "report_templates": ["iso_17025", "sgi_invias", "benchline_compact"],
            "lab_order_catalog": LAB_TEST_CATALOG,
        }

    @app.get("/api/benchmarks/verify")
    def verify_benchmarks():
        c_res = analyze_sample_full(bogota_clay_sample())
        s_res = analyze_sample_full(invias_subbase_sample())
        cl = c_res["classification"]
        ds = c_res["direct_shear"]
        pr = c_res["proctor"]
        con = c_res["consolidation"]
        rows = [
            {"id": "USCS-AASHTO-CH", "case": "ASTM D2487-17e1 / AASHTO M 145 (Arcilla Bogotá)", "ref": "CH / A-7-6 (41)", "calc": f"{cl['uscs']} / {cl['aashto']}", "pass": cl["uscs"] == "CH" and cl["aashto"] == "A-7-6 (41)"},
            {"id": "INV-E148-22-Subbase", "case": "AASHTO M 145 & CBR Subbase INVIAS 2022", "ref": "A-1-a / CBR ≥ 25%", "calc": f"{s_res['classification']['aashto_group']} / CBR {s_res['cbr']['cbr_95_pct']}%", "pass": s_res["classification"]["aashto_group"] == "A-1-a" and s_res["cbr"]["cbr_95_pct"] >= 25.0},
            {"id": "INV-E141-22-ZAV", "case": "Proctor γd máx < ZAV (Sr = 100%)", "ref": "< γ_ZAV", "calc": f"{pr['gamma_d_max_kn_m3']} kN/m³ (w={pr['w_opt_pct']}%)", "pass": pr["gamma_d_max_kn_m3"] < (2.66 * 9.81) / (1.0 + 2.66 * pr["w_opt_pct"] / 100.0)},
            {"id": "INV-E154-22-MC", "case": "Mohr-Coulomb Corte Directo (OLS R² > 0.99)", "ref": "c'=19.8 kPa, φ'=18.5°", "calc": f"c'={ds['c_kpa']} kPa, φ'={ds['phi_deg']}° (R²={ds['r2']})", "pass": abs(ds["c_kpa"] - 19.75) < 0.2 and abs(ds["phi_deg"] - 18.46) < 0.2 and ds["r2"] > 0.99},
            {"id": "INV-E151-22-Cons", "case": "Consolidación 1D Casagrande (Cc, σ'p, OCR)", "ref": "OCR > 1.2 (OC)", "calc": f"Cc={con['cc']} · σ'p={con['sigma_p_kpa']} kPa · OCR={con['ocr']}", "pass": con["cc"] > 0.4 and con["ocr"] > 1.2},
            {"id": "INV-E152-22-UCS", "case": "Compresión Inconfinada qu / Su / E50 (Arcilla Bogotá)", "ref": "qu=86.4 kPa, Su=43.2 kPa", "calc": f"qu={c_res['ucs']['qu_kpa']} kPa · Su={c_res['ucs']['su_kpa']} kPa · E50={c_res['ucs']['e50_mpa']} MPa", "pass": abs(c_res["ucs"]["qu_kpa"] - 86.4) < 0.2 and abs(c_res["ucs"]["su_kpa"] - 43.2) < 0.2 and c_res["ucs"]["e50_mpa"] > 1.0},
        ]
        return {"benchmarks": rows, "all_passed": all(r["pass"] for r in rows)}

    @app.get("/api/report-config")
    def get_report_config():
        return {"report_config": db.get_report_config()}

    @app.put("/api/report-config")
    def save_report_config(payload: dict[str, Any]):
        cfg = db.save_report_config(payload)
        return {"report_config": cfg}

    @app.get("/api/samples")
    def list_samples():
        return {"samples": db.list_samples()}

    @app.get("/api/samples/export/summary-pdf")
    def export_campaign_summary_pdf(inline: bool = False):
        full_samples = [s for row in db.list_samples() if (s := db.get_sample(row["id"]))]
        res_map = {s["id"]: analyze_sample_full(s) for s in full_samples}
        cfg = db.get_report_config()
        disp = "inline" if inline else "attachment"
        hdrs = {"Content-Disposition": f'{disp}; filename="Cuadro_Resumen_General_GeoLab.pdf"'}
        if inline:
            hdrs["Cache-Control"] = "no-store"
        return Response(build_campaign_summary_pdf(full_samples, res_map, cfg), media_type="application/pdf", headers=hdrs)

    @app.get("/api/samples/export/summary-xlsx")
    def export_campaign_summary_xlsx():
        full_samples = [s for row in db.list_samples() if (s := db.get_sample(row["id"]))]
        res_map = {s["id"]: analyze_sample_full(s) for s in full_samples}
        cfg = db.get_report_config()
        return Response(
            build_campaign_summary_xlsx(full_samples, res_map, cfg),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="Cuadro_Resumen_General_GeoLab.xlsx"'},
        )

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
    def export_sample(sid: int, fmt: str, template: str | None = None, inline: bool = False):
        s = db.get_sample(sid)
        if not s:
            raise HTTPException(status_code=404, detail="Muestra no encontrada.")
        res = analyze_sample_full(s)
        cfg = db.get_report_config()
        tpl = template or cfg.get("template_style") or "iso_17025"
        f = fmt.lower()
        disp = "inline" if inline else "attachment"
        if f == "pdf":
            hdrs = {"Content-Disposition": f'{disp}; filename="Informe_GeoLab_{tpl}_{sid}.pdf"'}
            if inline:
                hdrs["Cache-Control"] = "no-store"
            return Response(
                build_lab_pdf(s, res, report_config=cfg, template=tpl),
                media_type="application/pdf",
                headers=hdrs,
            )
        if f == "xlsx":
            return Response(
                build_lab_xlsx(s, res, report_config=cfg, template=tpl),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": f'attachment; filename="Ensayos_GeoLab_{tpl}_{sid}.xlsx"'},
            )
        if f == "slope-material":
            mat = json.dumps(build_slope_material_export(s, res), ensure_ascii=False, indent=2)
            return Response(mat.encode("utf-8"), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="Material_Slope_{sid}.json"'})
        if f == "geolab":
            blob = json.dumps({"sample": s, "results": res, "report_config": cfg}, ensure_ascii=False, indent=2)
            return Response(blob.encode("utf-8"), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="Muestra_{sid}.geolab"'})
        raise HTTPException(status_code=400, detail=f"Formato no soportado: {fmt}")

    # --- ÓRDENES DE ENSAYO E IMPORTACIÓN .GEORDER DESDE LOGS ---

    @app.get("/api/lab-orders")
    def list_orders():
        return {"orders": db.list_orders(), "catalog": LAB_TEST_CATALOG}

    @app.post("/api/lab-orders")
    def save_order(payload: dict[str, Any]):
        oid = db.save_order(payload)
        return {"id": oid, "order": db.get_order(oid), "orders": db.list_orders()}

    @app.delete("/api/lab-orders/{oid}")
    def delete_order(oid: int):
        ok = db.delete_order(oid)
        if not ok:
            raise HTTPException(status_code=404, detail="Orden no encontrada.")
        return {"orders": db.list_orders()}

    @app.post("/api/lab-orders/import-georder")
    async def import_georder(file: UploadFile = File(...), create_samples: bool = True):
        raw = await file.read()
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Archivo .georder.json inválido.") from exc
        if data.get("format") != "benchline-lab-order" or "order" not in data:
            raise HTTPException(status_code=400, detail="El JSON no corresponde a una orden de ensayo Benchline.")

        proj = data.get("project") or {}
        ord_in = dict(data["order"])
        ord_in["project_name"] = proj.get("name") or ord_in.get("project_name", "")
        ord_in["client"] = proj.get("client") or ord_in.get("client", "")
        oid = db.save_order(ord_in)

        # Sincronizar logos del cliente/empresa si venían en la orden
        cfg_patch: dict[str, Any] = {}
        if proj.get("client"):
            cfg_patch["client_name"] = proj["client"]
        if proj.get("logo_client_b64"):
            cfg_patch["logo_client_b64"] = proj["logo_client_b64"]
        if cfg_patch:
            db.save_report_config(cfg_patch)

        created_sids: list[int] = []
        if create_samples:
            base = bogota_clay_sample()
            for it in (ord_in.get("items") or [])[:12]:
                smp = dict(base)
                smp["name"] = f"{it.get('sample_code', 'M-01')} · {it.get('borehole', 'P-01')} ({it.get('uscs') or 'Suelo'})"
                smp["project_name"] = ord_in["project_name"]
                smp["client"] = ord_in["client"]
                smp["borehole"] = it.get("borehole", "P-01")
                smp["ref_spt"] = f"{it.get('sample_code', '')} ({it.get('sample_type', 'SS')})"
                smp["depth_from_m"] = float(it.get("depth_from_m") or 0.0)
                smp["depth_to_m"] = float(it.get("depth_to_m") or 1.0)
                smp["depth_m"] = round(0.5 * (smp["depth_from_m"] + smp["depth_to_m"]), 2)
                if it.get("description"):
                    smp["material_desc"] = it["description"]
                created_sids.append(db.save_sample(smp))

        return {
            "order_id": oid,
            "order": db.get_order(oid),
            "orders": db.list_orders(),
            "created_sample_ids": created_sids,
            "samples": db.list_samples(),
        }

    @app.get("/api/lab-orders/{oid}/export/{fmt}")
    def export_order(oid: int, fmt: str):
        order = db.get_order(oid)
        if not order:
            raise HTTPException(status_code=404, detail="Orden no encontrada.")
        cfg = db.get_report_config()
        num_safe = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in (order.get("order_number") or "OE"))
        f = fmt.lower().strip()
        if f == "pdf":
            return Response(
                build_lab_order_pdf(order, cfg),
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="Orden_Ensayos_{num_safe}.pdf"'},
            )
        if f == "xlsx":
            return Response(
                build_lab_order_xlsx(order, cfg),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": f'attachment; filename="Orden_Ensayos_{num_safe}.xlsx"'},
            )
        raise HTTPException(status_code=400, detail=f"Formato no soportado: {fmt}")

    return app
