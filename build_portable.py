"""Empaqueta GeoLab para Windows Portable (.zip), macOS (.app / .zip) o Linux (.tar.gz) con PyInstaller."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

from geolab import __version__

ROOT = Path(__file__).resolve().parent


def build_bundle() -> Path:
    dist_dir = ROOT / "dist"
    app_dir = dist_dir / "GeoLab"
    if app_dir.exists():
        shutil.rmtree(app_dir, ignore_errors=True)

    icon_path = ROOT / "geolab" / "static" / "assets" / "geolab_app.ico"
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onedir", "--windowed",
        "--name", "GeoLab",
        f"--add-data={ROOT / 'geolab' / 'static'}{os.pathsep}geolab/static",
        "--hidden-import=uvicorn.logging",
        "--hidden-import=uvicorn.loops",
        "--hidden-import=uvicorn.loops.auto",
        "--hidden-import=uvicorn.protocols",
        "--hidden-import=uvicorn.protocols.http",
        "--hidden-import=uvicorn.protocols.http.auto",
        "--hidden-import=uvicorn.lifespan",
        "--hidden-import=uvicorn.lifespan.on",
        "--hidden-import=webview",
    ]
    if sys.platform == "win32" and icon_path.exists():
        cmd.append(f"--icon={icon_path}")
    elif sys.platform == "darwin":
        cmd.append("--osx-bundle-identifier=io.github.benchlinelabs.geolab")
    cmd.append(str(ROOT / "run_geolab.py"))
    subprocess.run(cmd, cwd=ROOT, check=True)

    for doc_name in ("README.md", "LICENSE"):
        src_doc = ROOT / doc_name
        if src_doc.exists() and app_dir.exists():
            shutil.copy2(src_doc, app_dir / doc_name)

    if sys.platform == "darwin":
        mac_app = dist_dir / "GeoLab.app"
        zip_path = dist_dir / f"GeoLab-{__version__}-macOS.zip"
        if zip_path.exists():
            zip_path.unlink()
        if mac_app.exists():
            subprocess.run(["ditto", "-c", "-k", "--keepParent", str(mac_app), str(zip_path)], check=True)
            print(f"Paquete macOS GeoLab generado: {zip_path}")
            return mac_app
    elif sys.platform.startswith("linux"):
        tgz_path = dist_dir / f"GeoLab-{__version__}-Linux-x64.tar.gz"
        if tgz_path.exists():
            tgz_path.unlink()
        with tarfile.open(tgz_path, "w:gz") as tf:
            tf.add(app_dir, arcname="GeoLab")
        print(f"Paquete Linux GeoLab generado: {tgz_path}")
        return app_dir

    zip_path = dist_dir / f"GeoLab-{__version__}-Windows-Portable.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for file_p in app_dir.rglob("*"):
            if file_p.is_file():
                zf.write(file_p, Path("GeoLab") / file_p.relative_to(app_dir))
    print(f"Paquete portable GeoLab generado: {zip_path}")
    return app_dir


if __name__ == "__main__":
    build_bundle()
