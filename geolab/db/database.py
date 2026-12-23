"""Persistencia SQLite WAL, configuración corporativa de informes, órdenes de ensayo y muestras de referencia para GeoLab v1.2.0."""

from __future__ import annotations

import base64
import io
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from geolab.config import DEFAULT_DB_PATH

DEFAULT_LAB_REPORT_CONFIG: dict[str, Any] = {
    "template_style": "iso_17025",  # iso_17025 | sgi_invias | benchline_compact
    "include_cover_letter": True,
    "lab_name": "Benchline Laboratorio de Suelos, Rocas y Pavimentos",
    "lab_accreditation": "Sistema de Gestión ISO/IEC 17025 · Control de Calidad Geotécnica",
    "lab_address": "Bogotá D.C., Colombia",
    "lab_contact": "laboratorio@benchline.org",
    "client_name": "Consorcio Infraestructura Andina",
    "client_address": "Bogotá D.C., Colombia",
    "requested_by": "Ing. Geotecnista Residente",
    "contract_code": "CTO-LAB-2026-014",
    "report_number": "INF-LAB-2026-001",
    "format_code": "LAB-PO10-FOR71",
    "format_rev": "Rev. 02 · Vigencia 2026",
    "date_received": "2026-10-20",
    "date_start": "2026-10-21",
    "date_end": "2026-10-24",
    "date_issued": "2026-10-25",
    "ambient_temp_c": "21.4 °C",
    "ambient_rh_pct": "54 % HR",
    "equipment_balance": "Balanza Digital 0.01 g (BAL-04 · Cal. Vigente)",
    "equipment_oven": "Horno Convección 110 ± 5 °C (HOR-02)",
    "equipment_sieves": "Juego Tamices ASTM E11 (TAM-01)",
    "equipment_press": "Prensa CBR / Corte / Triaxial 50 kN (PRN-03)",
    "operator_name": "Téc. Lab. C. Gómez",
    "tech_reviewer_name": "Ing. L. Mendoza (Coord. Técnica)",
    "qa_reviewer_name": "Ing. M. Paredes (Calidad)",
    "director_name": "Ing. P. Perilla, MSc. (Director Lab.)",
    "logo_lab_b64": "",
    "logo_client_b64": "",
    "sig_operator_b64": "",
    "sig_reviewer_b64": "",
    "sig_director_b64": "",
    "observations": (
        "1. Los resultados consignados corresponden exclusivamente a la muestra recibida y ensayada en laboratorio.\n"
        "2. Todos los procedimientos se ejecutaron conforme a las normas INVIAS 2022 (INV E-22) y ASTM vigentes.\n"
        "3. Las condiciones ambientales de temperatura y humedad relativa se verificaron antes y durante cada ensayo.\n"
        "4. Prohibida la reproducción parcial de este informe sin autorización escrita del laboratorio emisor."
    ),
}


def merge_lab_config(raw: dict[str, Any] | None) -> dict[str, Any]:
    cfg = dict(DEFAULT_LAB_REPORT_CONFIG)
    if isinstance(raw, dict):
        for k, v in raw.items():
            if v is not None:
                cfg[k] = v
    return cfg


def _make_specimen_photo_b64(code: str, stage: str, tone: tuple[int, int, int], fractured: bool = False) -> str:
    """Genera fotografía técnica sintética de muestra/probeta para previsualización del registro fotográfico."""
    w, h = 440, 290
    img = Image.new("RGB", (w, h), (239, 242, 246))
    draw = ImageDraw.Draw(img)
    # Superficie de laboratorio / bandeja
    draw.rectangle([16, 22, w - 16, h - 46], fill=(224, 228, 234), outline=(71, 85, 105), width=2)
    r, g, b = tone
    dark = (max(0, r - 48), max(0, g - 48), max(0, b - 48))
    light = (min(255, r + 24), min(255, g + 24), min(255, b + 24))
    # Probeta cilíndrica / bloque de suelo
    cx, cy = w // 2, 134
    rx, ry = 76, 64
    draw.rectangle([cx - rx, cy - ry, cx + rx, cy + ry], fill=(r, g, b), outline=dark, width=2)
    draw.ellipse([cx - rx, cy - ry - 12, cx + rx, cy - ry + 12], fill=light, outline=dark, width=2)
    draw.ellipse([cx - rx, cy + ry - 12, cx + rx, cy + ry + 12], fill=(r, g, b), outline=dark, width=2)
    if fractured:
        # Plano de falla por corte
        draw.line([(cx - rx + 6, cy - 28), (cx + rx - 6, cy + 32)], fill=(45, 32, 24), width=3)
        draw.line([(cx - rx + 12, cy - 18), (cx + rx - 14, cy + 36)], fill=(65, 50, 40), width=2)
    # Tarjeta identificadora de laboratorio
    draw.rectangle([28, 36, 152, 92], fill=(255, 255, 255), outline=(30, 41, 59), width=1)
    draw.text((36, 44), f"MUESTRA: {code}", fill=(20, 52, 82))
    draw.text((36, 62), stage[:18], fill=(51, 65, 85))
    # Escala inferior
    draw.rectangle([16, h - 38, w - 16, h - 14], fill=(20, 38, 58))
    for i in range(9):
        x0 = 28 + i * 42
        draw.rectangle([x0, h - 32, x0 + 20, h - 24], fill=(250, 250, 250) if i % 2 == 0 else (196, 146, 68))
    draw.text((22, 5), f"{code} — {stage}", fill=(20, 32, 46))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def bogota_clay_sample() -> dict[str, Any]:
    """Arcilla lacustre de la Sabana de Bogotá (CH) con caracterización completa, corte, triaxial y consolidación."""
    return {
        "name": "M-01 · Arcilla Lacustre Sabana de Bogotá (CH)",
        "project_name": "Caracterización Geotécnica Intercambiador Bogotá D.C.",
        "client": "Consorcio Infraestructura Andina",
        "borehole": "P-01",
        "lab_sample_code": "LAB-26-0142",
        "ref_spt": "SH-01 (Tubo Shelby)",
        "abscissa": "K0+180 · Pila 2",
        "material_desc": "Arcilla gris plástica blanda a media con vetas orgánicas (Formación Sabana)",
        "depth_m": 6.5,
        "depth_from_m": 6.0,
        "depth_to_m": 6.6,
        "wn_pct": 54.2,
        "gs": 2.66,
        "gamma_nat_kn_m3": 16.45,
        "proctor_method": "Estándar (INV E-141-22)",
        "sieves": [
            {"label": "No. 4", "mm": 4.75, "pct_pass": 100.0},
            {"label": "No. 10", "mm": 2.00, "pct_pass": 99.4},
            {"label": "No. 40", "mm": 0.425, "pct_pass": 97.2},
            {"label": "No. 100", "mm": 0.150, "pct_pass": 93.8},
            {"label": "No. 200", "mm": 0.075, "pct_pass": 91.5},
            {"label": "Hidr. 20µm", "mm": 0.020, "pct_pass": 76.0},
            {"label": "Hidr. 5µm", "mm": 0.005, "pct_pass": 52.0},
            {"label": "Hidr. 2µm", "mm": 0.002, "pct_pass": 36.0},
        ],
        "ll_points": [
            {"blows": 34, "w_pct": 63.2},
            {"blows": 26, "w_pct": 66.8},
            {"blows": 19, "w_pct": 70.5},
            {"blows": 14, "w_pct": 74.1},
        ],
        "pl_values": [28.4, 29.1, 28.7],
        "proctor_points": [
            {"w_pct": 18.0, "gamma_d_kn_m3": 14.15},
            {"w_pct": 21.5, "gamma_d_kn_m3": 14.95},
            {"w_pct": 24.5, "gamma_d_kn_m3": 15.32},
            {"w_pct": 27.5, "gamma_d_kn_m3": 14.88},
            {"w_pct": 30.5, "gamma_d_kn_m3": 14.10},
        ],
        "cbr_specimens": [
            {"blows": 12, "gamma_d_kn_m3": 14.10, "stress_01_mpa": 0.24, "stress_02_mpa": 0.34, "swell_pct": 2.8},
            {"blows": 25, "gamma_d_kn_m3": 14.65, "stress_01_mpa": 0.36, "stress_02_mpa": 0.51, "swell_pct": 2.1},
            {"blows": 56, "gamma_d_kn_m3": 15.25, "stress_01_mpa": 0.52, "stress_02_mpa": 0.72, "swell_pct": 1.6},
        ],
        "direct_shear": [
            {"sigma_n_kpa": 50.0, "tau_peak_kpa": 36.2},
            {"sigma_n_kpa": 100.0, "tau_peak_kpa": 53.5},
            {"sigma_n_kpa": 200.0, "tau_peak_kpa": 86.4},
        ],
        "triaxial_type": "CU",
        "triaxial_stages": [
            {"sigma3_kpa": 100.0, "deviator_kpa": 88.0, "u_failure_kpa": 38.0},
            {"sigma3_kpa": 200.0, "deviator_kpa": 146.0, "u_failure_kpa": 72.0},
            {"sigma3_kpa": 300.0, "deviator_kpa": 205.0, "u_failure_kpa": 104.0},
        ],
        "ucs_points": [
            {"strain_pct": 0.0, "stress_kpa": 0.0},
            {"strain_pct": 0.8, "stress_kpa": 24.0},
            {"strain_pct": 1.6, "stress_kpa": 46.5},
            {"strain_pct": 2.8, "stress_kpa": 68.0},
            {"strain_pct": 4.2, "stress_kpa": 82.0},
            {"strain_pct": 5.5, "stress_kpa": 86.4},
            {"strain_pct": 7.0, "stress_kpa": 80.5},
            {"strain_pct": 9.0, "stress_kpa": 71.0},
        ],
        "consolidation": {
            "sigma_v0_kpa": 75.0,
            "hdr_mm": 9.8,
            "t50_min": 18.5,
            "loads": [
                {"sigma_kpa": 12.5, "e": 1.68},
                {"sigma_kpa": 25.0, "e": 1.65},
                {"sigma_kpa": 50.0, "e": 1.61},
                {"sigma_kpa": 100.0, "e": 1.54},
                {"sigma_kpa": 200.0, "e": 1.38},
                {"sigma_kpa": 400.0, "e": 1.19},
                {"sigma_kpa": 800.0, "e": 1.00},
            ],
            "unloads": [
                {"sigma_kpa": 800.0, "e": 1.00},
                {"sigma_kpa": 200.0, "e": 1.06},
                {"sigma_kpa": 50.0, "e": 1.13},
            ],
        },
        "photos": [
            {
                "title": "Probeta inicial tallada (SH-01)",
                "category": "Probeta Antes de Falla",
                "caption": "Estado inicial antes de montaje en celda triaxial / corte directo",
                "data_uri": _make_specimen_photo_b64("M-01", "Probeta Inicial", (142, 126, 108), fractured=False),
            },
            {
                "title": "Probeta después de falla por corte",
                "category": "Probeta Después de Falla",
                "caption": "Plano de falla definido tras aplicación de esfuerzo desviador",
                "data_uri": _make_specimen_photo_b64("M-01", "Despues de Falla", (134, 118, 100), fractured=True),
            },
        ],
    }


def invias_subbase_sample() -> dict[str, Any]:
    """Subbase granular INVIAS Art. 320 (GW-GM / A-1-a) con Proctor Modificado y CBR alto."""
    return {
        "name": "M-02 · Subbase Granular INVIAS Art. 320 (GW-GM)",
        "project_name": "Control de Calidad Pavimentos — Corredor Vial",
        "client": "Concesión Vial Andina",
        "borehole": "Cantera Norte",
        "lab_sample_code": "LAB-26-0148",
        "ref_spt": "L-03 (Lona / Acopio)",
        "abscissa": "K4+320 · Capa Subbase",
        "material_desc": "Grava bien gradada con limo de trituración (Subbase Granular SBG-38)",
        "depth_m": 0.0,
        "depth_from_m": 0.0,
        "depth_to_m": 0.35,
        "wn_pct": 5.8,
        "gs": 2.71,
        "gamma_nat_kn_m3": 21.85,
        "proctor_method": "Modificado (INV E-142-22)",
        "sieves": [
            {"label": '2"', "mm": 50.0, "pct_pass": 100.0},
            {"label": '1"', "mm": 25.0, "pct_pass": 84.0},
            {"label": '3/8"', "mm": 9.50, "pct_pass": 58.0},
            {"label": "No. 4", "mm": 4.75, "pct_pass": 42.0},
            {"label": "No. 10", "mm": 2.00, "pct_pass": 28.0},
            {"label": "No. 40", "mm": 0.425, "pct_pass": 14.5},
            {"label": "No. 200", "mm": 0.075, "pct_pass": 7.4},
        ],
        "ll_points": [
            {"blows": 30, "w_pct": 19.5},
            {"blows": 22, "w_pct": 20.8},
        ],
        "pl_values": [17.8, 18.1],
        "proctor_points": [
            {"w_pct": 4.2, "gamma_d_kn_m3": 19.85},
            {"w_pct": 5.8, "gamma_d_kn_m3": 20.92},
            {"w_pct": 7.1, "gamma_d_kn_m3": 21.58},
            {"w_pct": 8.4, "gamma_d_kn_m3": 21.18},
            {"w_pct": 9.7, "gamma_d_kn_m3": 20.30},
        ],
        "cbr_specimens": [
            {"blows": 12, "gamma_d_kn_m3": 19.95, "stress_01_mpa": 1.85, "stress_02_mpa": 2.75, "swell_pct": 0.1},
            {"blows": 25, "gamma_d_kn_m3": 20.68, "stress_01_mpa": 2.95, "stress_02_mpa": 4.25, "swell_pct": 0.05},
            {"blows": 56, "gamma_d_kn_m3": 21.48, "stress_01_mpa": 4.35, "stress_02_mpa": 6.40, "swell_pct": 0.02},
        ],
        "direct_shear": [
            {"sigma_n_kpa": 50.0, "tau_peak_kpa": 46.0},
            {"sigma_n_kpa": 100.0, "tau_peak_kpa": 84.0},
            {"sigma_n_kpa": 200.0, "tau_peak_kpa": 161.0},
        ],
        "triaxial_type": "CD",
        "triaxial_stages": [
            {"sigma3_kpa": 50.0, "deviator_kpa": 168.0, "u_failure_kpa": 0.0},
            {"sigma3_kpa": 100.0, "deviator_kpa": 320.0, "u_failure_kpa": 0.0},
            {"sigma3_kpa": 200.0, "deviator_kpa": 615.0, "u_failure_kpa": 0.0},
        ],
        "ucs_points": [],
        "consolidation": {
            "sigma_v0_kpa": 50.0,
            "hdr_mm": 10.0,
            "t50_min": 2.0,
            "loads": [
                {"sigma_kpa": 25.0, "e": 0.42},
                {"sigma_kpa": 100.0, "e": 0.40},
                {"sigma_kpa": 400.0, "e": 0.36},
            ],
            "unloads": [{"sigma_kpa": 400.0, "e": 0.36}, {"sigma_kpa": 50.0, "e": 0.37}],
        },
        "photos": [
            {
                "title": "Material granular en recepción (SBG-38)",
                "category": "Muestra Inicial",
                "caption": "Agregado granular cuarteado previo a tamizado y Proctor Modificado",
                "data_uri": _make_specimen_photo_b64("M-02", "Subbase Granular", (152, 158, 166), fractured=False),
            },
        ],
    }


def residual_silt_sample() -> dict[str, Any]:
    """Limo residual andino (ML / A-4) típico de laderas en la Cordillera Central."""
    return {
        "name": "M-03 · Limo Residual Andino (ML)",
        "project_name": "Estabilidad de Laderas Eje Cafetero",
        "client": "Estudios Geotécnicos Cordillera",
        "borehole": "AP-04",
        "lab_sample_code": "LAB-26-0155",
        "ref_spt": "BL-02 (Bloque Inalterado)",
        "abscissa": "K12+640 · Talud Izquierdo",
        "material_desc": "Limo arenoso pardo amarillento de origen volcánico residual",
        "depth_m": 2.4,
        "depth_from_m": 2.2,
        "depth_to_m": 2.6,
        "wn_pct": 29.5,
        "gs": 2.67,
        "gamma_nat_kn_m3": 18.40,
        "proctor_method": "Estándar (INV E-141-22)",
        "sieves": [
            {"label": "No. 4", "mm": 4.75, "pct_pass": 98.0},
            {"label": "No. 10", "mm": 2.00, "pct_pass": 92.5},
            {"label": "No. 40", "mm": 0.425, "pct_pass": 78.0},
            {"label": "No. 100", "mm": 0.150, "pct_pass": 66.2},
            {"label": "No. 200", "mm": 0.075, "pct_pass": 58.4},
            {"label": "Hidr. 10µm", "mm": 0.010, "pct_pass": 28.0},
        ],
        "ll_points": [
            {"blows": 33, "w_pct": 35.4},
            {"blows": 24, "w_pct": 38.2},
            {"blows": 16, "w_pct": 41.3},
        ],
        "pl_values": [29.4, 30.2, 29.8],
        "proctor_points": [
            {"w_pct": 14.0, "gamma_d_kn_m3": 15.85},
            {"w_pct": 17.5, "gamma_d_kn_m3": 16.90},
            {"w_pct": 20.5, "gamma_d_kn_m3": 17.35},
            {"w_pct": 23.5, "gamma_d_kn_m3": 16.75},
            {"w_pct": 26.5, "gamma_d_kn_m3": 15.80},
        ],
        "cbr_specimens": [
            {"blows": 12, "gamma_d_kn_m3": 15.90, "stress_01_mpa": 0.45, "stress_02_mpa": 0.68, "swell_pct": 0.8},
            {"blows": 25, "gamma_d_kn_m3": 16.55, "stress_01_mpa": 0.72, "stress_02_mpa": 1.05, "swell_pct": 0.6},
            {"blows": 56, "gamma_d_kn_m3": 17.28, "stress_01_mpa": 1.15, "stress_02_mpa": 1.65, "swell_pct": 0.4},
        ],
        "direct_shear": [
            {"sigma_n_kpa": 50.0, "tau_peak_kpa": 43.0},
            {"sigma_n_kpa": 100.0, "tau_peak_kpa": 70.5},
            {"sigma_n_kpa": 200.0, "tau_peak_kpa": 124.0},
        ],
        "triaxial_type": "CU",
        "triaxial_stages": [
            {"sigma3_kpa": 100.0, "deviator_kpa": 142.0, "u_failure_kpa": 24.0},
            {"sigma3_kpa": 200.0, "deviator_kpa": 258.0, "u_failure_kpa": 46.0},
            {"sigma3_kpa": 300.0, "deviator_kpa": 374.0, "u_failure_kpa": 68.0},
        ],
        "ucs_points": [
            {"strain_pct": 0.0, "stress_kpa": 0.0},
            {"strain_pct": 0.6, "stress_kpa": 38.0},
            {"strain_pct": 1.3, "stress_kpa": 76.0},
            {"strain_pct": 2.2, "stress_kpa": 114.0},
            {"strain_pct": 3.4, "stress_kpa": 142.0},
            {"strain_pct": 4.8, "stress_kpa": 128.0},
            {"strain_pct": 6.5, "stress_kpa": 108.0},
        ],
        "consolidation": {
            "sigma_v0_kpa": 45.0,
            "hdr_mm": 10.0,
            "t50_min": 6.5,
            "loads": [
                {"sigma_kpa": 12.5, "e": 0.94},
                {"sigma_kpa": 25.0, "e": 0.92},
                {"sigma_kpa": 50.0, "e": 0.89},
                {"sigma_kpa": 100.0, "e": 0.84},
                {"sigma_kpa": 200.0, "e": 0.76},
                {"sigma_kpa": 400.0, "e": 0.67},
            ],
            "unloads": [{"sigma_kpa": 400.0, "e": 0.67}, {"sigma_kpa": 50.0, "e": 0.71}],
        },
        "photos": [
            {
                "title": "Bloque inalterado AP-04 (2.4 m)",
                "category": "Muestra Inicial",
                "caption": "Limo residual volcánico previo a tallado de probetas de corte directo",
                "data_uri": _make_specimen_photo_b64("M-03", "Bloque Inalterado", (174, 146, 108), fractured=False),
            },
        ],
    }


SAMPLE_PRESETS = {
    "bogota_clay": bogota_clay_sample,
    "invias_subbase": invias_subbase_sample,
    "residual_silt": residual_silt_sample,
}


class GeoLabDatabase:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path or DEFAULT_DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        if self.count_samples() == 0:
            self.save_sample(bogota_clay_sample())
            self.save_sample(invias_subbase_sample())
            self.save_sample(residual_silt_sample())
        if len(self.list_orders()) == 0:
            self.save_order({
                "order_number": "OE-LAB-2026-001",
                "order_type": "suelos",
                "order_date": "2026-10-20",
                "project_name": "Caracterización Geotécnica Intercambiador Bogotá D.C.",
                "client": "Consorcio Infraestructura Andina",
                "requester": "Ing. Geotecnista Residente",
                "lab_name": DEFAULT_LAB_REPORT_CONFIG["lab_name"],
                "assigned_to": "Coord. Laboratorio Suelos",
                "date_assigned": "2026-10-20",
                "date_delivery": "2026-10-26",
                "contract_ref": "CTO-LAB-2026-014",
                "notes": "1. Aplicar normativa INVIAS 2022 y ASTM vigente.\n2. Registrar fotografías de falla en corte directo y triaxial.",
                "items": [
                    {"borehole": "P-01", "sample_code": "M-01", "sample_type": "SH", "depth_from_m": 6.0, "depth_to_m": 6.6, "uscs": "CH", "tests": {"w_nat": True, "gran_lav": True, "atterberg": True, "corte_dir": True, "triaxial": True, "consolidacion": True}},
                    {"borehole": "Cantera", "sample_code": "M-02", "sample_type": "L", "depth_from_m": 0.0, "depth_to_m": 0.35, "uscs": "GW-GM", "tests": {"w_nat": True, "gran_lav": True, "atterberg": True, "proctor_mod": True, "cbr": True}},
                    {"borehole": "AP-04", "sample_code": "M-03", "sample_type": "BL", "depth_from_m": 2.2, "depth_to_m": 2.6, "uscs": "ML", "tests": {"w_nat": True, "gran_lav": True, "atterberg": True, "corte_dir": True}},
                ],
            })

    def _conn(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.db_path)
        con.row_factory = sqlite3.Row
        return con

    def _init_schema(self) -> None:
        with self._conn() as con:
            con.execute("PRAGMA journal_mode=WAL;")
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS lab_samples (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS lab_settings (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS lab_orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_number TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                """
            )

    def get_report_config(self) -> dict[str, Any]:
        with self._conn() as con:
            row = con.execute("SELECT value_json FROM lab_settings WHERE key='report_config'").fetchone()
            raw = json.loads(row["value_json"]) if row else {}
            return merge_lab_config(raw)

    def save_report_config(self, cfg_update: dict[str, Any]) -> dict[str, Any]:
        merged = merge_lab_config({**self.get_report_config(), **(cfg_update or {})})
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._conn() as con:
            con.execute(
                """
                INSERT INTO lab_settings (key, value_json, updated_at) VALUES ('report_config', ?, ?)
                ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json, updated_at=excluded.updated_at
                """,
                (json.dumps(merged, ensure_ascii=False), now),
            )
        return merged

    def count_samples(self) -> int:
        with self._conn() as con:
            return int(con.execute("SELECT COUNT(*) FROM lab_samples").fetchone()[0])

    def list_samples(self) -> list[dict[str, Any]]:
        with self._conn() as con:
            rows = con.execute("SELECT id, name, updated_at FROM lab_samples ORDER BY id ASC").fetchall()
            return [dict(r) for r in rows]

    def get_sample(self, sid: int) -> dict[str, Any] | None:
        with self._conn() as con:
            row = con.execute("SELECT id, payload_json FROM lab_samples WHERE id = ?", (sid,)).fetchone()
            if not row:
                return None
            data = json.loads(row["payload_json"])
            data["id"] = int(row["id"])
            data.setdefault("photos", [])
            return data

    def save_sample(self, data: dict[str, Any], sid: int | None = None) -> int:
        clean = dict(data)
        clean.pop("id", None)
        name = str(clean.get("name") or "Nueva Muestra")
        blob = json.dumps(clean, ensure_ascii=False)
        with self._conn() as con:
            if sid is not None:
                cur = con.execute(
                    "UPDATE lab_samples SET name=?, payload_json=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (name, blob, sid),
                )
                if cur.rowcount > 0:
                    return int(sid)
            cur = con.execute("INSERT INTO lab_samples (name, payload_json) VALUES (?, ?)", (name, blob))
            return int(cur.lastrowid)

    def delete_sample(self, sid: int) -> bool:
        with self._conn() as con:
            cur = con.execute("DELETE FROM lab_samples WHERE id = ?", (sid,))
            return cur.rowcount > 0

    # --- Órdenes de Ensayo ---

    def list_orders(self) -> list[dict[str, Any]]:
        with self._conn() as con:
            rows = con.execute("SELECT id, order_number, payload_json, updated_at FROM lab_orders ORDER BY id DESC").fetchall()
            out = []
            for r in rows:
                d = json.loads(r["payload_json"])
                d["id"] = int(r["id"])
                d["updated_at"] = r["updated_at"]
                out.append(d)
            return out

    def get_order(self, oid: int) -> dict[str, Any] | None:
        with self._conn() as con:
            r = con.execute("SELECT id, payload_json, updated_at FROM lab_orders WHERE id = ?", (oid,)).fetchone()
            if not r:
                return None
            d = json.loads(r["payload_json"])
            d["id"] = int(r["id"])
            d["updated_at"] = r["updated_at"]
            return d

    def save_order(self, data: dict[str, Any], oid: int | None = None) -> int:
        clean = dict(data)
        oid_use = oid if oid is not None else clean.get("id")
        clean.pop("id", None)
        num = str(clean.get("order_number") or "OE-LAB-001")
        blob = json.dumps(clean, ensure_ascii=False)
        with self._conn() as con:
            if oid_use is not None:
                cur = con.execute(
                    "UPDATE lab_orders SET order_number=?, payload_json=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (num, blob, int(oid_use)),
                )
                if cur.rowcount > 0:
                    return int(oid_use)
            cur = con.execute("INSERT INTO lab_orders (order_number, payload_json) VALUES (?, ?)", (num, blob))
            return int(cur.lastrowid)

    def delete_order(self, oid: int) -> bool:
        with self._conn() as con:
            cur = con.execute("DELETE FROM lab_orders WHERE id = ?", (oid,))
            return cur.rowcount > 0
