"""Pruebas automatizadas de GeoLab v1.3.0: motores INV E-22/ASTM, UCS, fases, Cuadro Resumen General, 3 estilos PDF/Excel y .georder."""

from __future__ import annotations

import base64
import io
import json
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from PIL import Image
from pypdf import PdfReader

from geolab import config as cfg_mod
from geolab.api.server import analyze_sample_full, create_app
from geolab.db.database import bogota_clay_sample, invias_subbase_sample, residual_silt_sample
from geolab.launcher import _DEVNULL_STREAMS, ensure_stdio, resolve_uvicorn_log_config


def _dummy_png_b64(color: tuple[int, int, int]) -> str:
    img = Image.new("RGB", (110, 44), color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def test_classification_uscs_aashto_across_presets() -> None:
    r_clay = analyze_sample_full(bogota_clay_sample())
    assert r_clay["classification"]["uscs"] == "CH"
    assert r_clay["classification"]["aashto_group"] == "A-7-6"
    assert r_clay["classification"]["atterberg"]["ll_pct"] > 50.0

    r_sub = analyze_sample_full(invias_subbase_sample())
    assert r_sub["classification"]["uscs"] in ("GW-GM", "GP-GM", "GW")
    assert r_sub["classification"]["aashto_group"] == "A-1-a"
    assert r_sub["cbr"]["cbr_95_pct"] > 25.0

    r_silt = analyze_sample_full(residual_silt_sample())
    assert r_silt["classification"]["uscs"] == "ML"
    assert r_silt["direct_shear"]["phi_deg"] > 20.0
    assert r_silt["consolidation"]["cc"] > 0.05


def test_compaction_strength_and_consolidation_physics() -> None:
    r = analyze_sample_full(bogota_clay_sample())
    assert 20.0 < r["proctor"]["w_opt_pct"] < 28.0
    assert 14.5 < r["proctor"]["gamma_d_max_kn_m3"] < 16.5
    assert r["direct_shear"]["c_kpa"] > 10.0 and r["direct_shear"]["r2"] > 0.99
    assert r["triaxial"]["phi_eff_deg"] > 12.0 and len(r["triaxial"]["circles"]) == 3
    assert r["consolidation"]["sigma_p_kpa"] > 50.0 and r["consolidation"]["ocr"] >= 0.8
    assert r["ucs"]["has_data"] is True and abs(r["ucs"]["qu_kpa"] - 86.4) < 0.2 and abs(r["ucs"]["su_kpa"] - 43.2) < 0.2 and r["ucs"]["e50_mpa"] > 1.0
    assert r["phases"]["gamma_d_kn_m3"] > 9.0 and 0.5 < r["phases"]["void_ratio_e"] < 2.2 and 50.0 <= r["phases"]["saturation_sr_pct"] <= 100.0


def test_api_endpoints_templates_orders_and_slope_bridge(tmp_path: Path) -> None:
    app = create_app(tmp_path / "test_geolab.db")
    client = TestClient(app)
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and set(h["report_templates"]) == {"iso_17025", "sgi_invias", "benchline_compact"}
    samples = client.get("/api/samples").json()["samples"]
    assert len(samples) == 3
    sid = samples[0]["id"]
    an = client.post(f"/api/samples/{sid}/analyze")
    assert an.status_code == 200 and an.json()["classification"]["uscs"] == "CH"

    # Configurar logos y firmas
    cfg_r = client.put(
        "/api/report-config",
        json={
            "template_style": "iso_17025",
            "include_cover_letter": True,
            "report_number": "INF-QA-2026-01",
            "logo_lab_b64": _dummy_png_b64((20, 52, 82)),
            "logo_client_b64": _dummy_png_b64((13, 79, 67)),
            "sig_operator_b64": _dummy_png_b64((40, 40, 40)),
            "sig_reviewer_b64": _dummy_png_b64((30, 30, 30)),
            "sig_director_b64": _dummy_png_b64((20, 20, 20)),
        },
    )
    assert cfg_r.status_code == 200 and cfg_r.json()["report_config"]["report_number"] == "INF-QA-2026-01"

    # Verificar los 3 estilos de informe en PDF y Excel
    expected_pages = {"iso_17025": 4, "sgi_invias": 2, "benchline_compact": 1}
    for tpl, min_pages in expected_pages.items():
        pdf_r = client.get(f"/api/samples/{sid}/export/pdf?template={tpl}")
        assert pdf_r.status_code == 200
        reader = PdfReader(io.BytesIO(pdf_r.content))
        assert len(reader.pages) >= min_pages

        xls_r = client.get(f"/api/samples/{sid}/export/xlsx?template={tpl}")
        assert xls_r.status_code == 200
        wb = load_workbook(io.BytesIO(xls_r.content), data_only=False)
        assert "Resumen_Lab" in wb.sheetnames and "Corte_MohrCoulomb" in wb.sheetnames and "Compresion_Inconfinada" in wb.sheetnames
        assert str(wb["Corte_MohrCoulomb"]["C2"].value).startswith("=")

    # Cuadro Resumen General Multi-Muestra (PDF Carta Apaisada + Excel formulado con AVERAGE/MIN/MAX)
    sum_pdf = client.get("/api/samples/export/summary-pdf?inline=1")
    assert sum_pdf.status_code == 200 and "inline;" in sum_pdf.headers.get("content-disposition", "")
    assert len(PdfReader(io.BytesIO(sum_pdf.content)).pages) >= 1
    sum_xls = client.get("/api/samples/export/summary-xlsx")
    assert sum_xls.status_code == 200
    wb_sum = load_workbook(io.BytesIO(sum_xls.content), data_only=False)
    assert "Cuadro_Resumen_General" in wb_sum.sheetnames
    ws_s = wb_sum["Cuadro_Resumen_General"]
    assert any("AVERAGE(" in str(ws_s.cell(r, 5).value or "") for r in range(6, ws_s.max_row + 1))

    # Importación .georder desde Logs y exportación de Orden PDF y Excel
    georder_blob = json.dumps({
        "format": "benchline-lab-order",
        "project": {"name": "Corredor Prueba", "client": "Entidad Prueba"},
        "order": {
            "order_number": "OE-BRIDGE-01",
            "order_type": "pavimentos",
            "order_date": "2026-10-25",
            "items": [
                {"borehole": "P-01", "sample_code": "M-10", "sample_type": "B", "depth_from_m": 0.5, "depth_to_m": 1.0, "uscs": "GW", "tests": {"w_nat": True, "proctor_mod": True, "cbr": True}}
            ],
        },
    }).encode("utf-8")
    imp_r = client.post("/api/lab-orders/import-georder", files={"file": ("orden.georder.json", georder_blob, "application/json")})
    assert imp_r.status_code == 200 and len(imp_r.json()["created_sample_ids"]) == 1
    oid = imp_r.json()["order_id"]

    ord_pdf = client.get(f"/api/lab-orders/{oid}/export/pdf")
    assert ord_pdf.status_code == 200 and len(PdfReader(io.BytesIO(ord_pdf.content)).pages) == 1
    ord_xlsx = client.get(f"/api/lab-orders/{oid}/export/xlsx")
    assert ord_xlsx.status_code == 200 and "Orden_de_Ensayos" in load_workbook(io.BytesIO(ord_xlsx.content)).sheetnames

    mat_r = client.get(f"/api/samples/{sid}/export/slope-material")
    assert mat_r.status_code == 200 and mat_r.json()["model"] == "mohr_coulomb"
    assert client.get(f"/api/samples/{sid}/export/geolab").status_code == 200
    qa = client.get("/api/benchmarks/verify")
    assert qa.status_code == 200 and qa.json()["all_passed"] is True, f"GeoLab QA failed: {qa.json()}"


def test_windowless_and_cross_platform_paths(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("sys.stdout", None)
    monkeypatch.setattr("sys.stderr", None)
    has_c = ensure_stdio()
    assert has_c is False and resolve_uvicorn_log_config(has_c) is None
    while _DEVNULL_STREAMS:
        _DEVNULL_STREAMS.pop().close()

    port_dir = tmp_path / "GeoLabPortable"
    port_dir.mkdir(parents=True)
    monkeypatch.setattr("sys.frozen", True, raising=False)
    monkeypatch.setattr("sys.executable", str(port_dir / "GeoLab.exe"))
    monkeypatch.setattr("sys.platform", "win32")
    assert cfg_mod._resolve_writable_dir() == port_dir / "data"

    (port_dir / "unins000.exe").write_text("", encoding="utf-8")
    loc = tmp_path / "LocalApp"
    monkeypatch.setenv("LOCALAPPDATA", str(loc))
    assert cfg_mod._resolve_writable_dir() == loc / "Benchline" / "GeoLab"

    home = tmp_path / "home"
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr("sys.platform", "darwin")
    monkeypatch.setattr("sys.executable", str(tmp_path / "GeoLab.app" / "Contents" / "MacOS" / "GeoLab"))
    assert cfg_mod._resolve_writable_dir() == home / "Library" / "Application Support" / "Benchline" / "GeoLab"
