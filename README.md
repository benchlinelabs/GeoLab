# Benchline GeoLab v1.2.0

Software de escritorio de código abierto para **Laboratorio de Suelos, Rocas y Pavimentos** alineado con normas **INVIAS 2022 (`INV E-122` a `E-154-22`)** y **ASTM vigentes**, con plantillas de informes corporativos (ISO/IEC 17025, SGI Consultoría INVIAS y Ejecutivo), registro fotográfico, logos/firmas, módulo de **Órdenes de Ensayo** y puente directo con **Benchline Logs** y **Benchline Slope**.

---

## Descargas e Instalación Multiplataforma

| Plataforma | Formato | Uso recomendado |
| --- | --- | --- |
| **Windows (Instalador)** | `GeoLab-Setup-1.2.0.exe` | Instalación clásica en `%LOCALAPPDATA%\Programs\GeoLab` |
| **Windows Portable** | `GeoLab-1.2.0-Windows-Portable.zip` | Ejecución directa desde USB o carpeta local (`./data/geolab.db`) |
| **macOS** | `GeoLab-1.2.0-macOS.dmg` / `GeoLab-1.2.0-macOS.zip` | Aplicación nativa macOS (`~/Library/Application Support/Benchline/GeoLab`) |
| **Linux** | `GeoLab-1.2.0-Linux-x64.tar.gz` | Binario portátil Linux (`~/.local/share/benchline-geolab`) |
| **Paquete Python (`pip`)** | `geolab-studio` | `pip install git+https://github.com/benchlinelabs/GeoLab.git` y comando `geolab-app` |

---

## Ensayos y Formatos Implementados

- **Granulometría y Límites de Atterberg (`INV E-122/123/125/126/214-22 · ASTM D2216-19 / D6913-17 / D4318-17e1`)**: interpolación semilogarítmica ($D_{10}, D_{30}, D_{60}, C_u, C_c$), curva de fluidez ($LL$ a 25 golpes), Carta de Casagrande (Línea A/U) y clasificación dual **USCS (`ASTM D2487-17e1`) + AASHTO M 145-91(2021)**.
- **Compactación Proctor y CBR (`INV E-141/142/148-22 · ASTM D698 / D1557 / D1883-21`)**: ajuste polinómico de $w_{\text{opt}}$ y $\gamma_{d,\max}$, curva de Cero Vacíos de Aire ($S_r = 100\%$), interpolación **CBR al 95% y 98%** y Módulo Resiliente $M_r$.
- **Resistencia al Corte (`INV E-153/154-22 · ASTM D3080-11 / D4767-20`)**: regresión Mohr-Coulomb ($c', \phi', R^2$) para Corte Directo y Triaxial CU/CD con trazado de **Círculos de Mohr efectivos**.
- **Consolidación Unidimensional 1D (`INV E-151-22 · ASTM D2435-20`)**: curva $e\text{ vs }\log(\sigma'_v)$, determinación automática de $\sigma'_p$ por método geométrico de Casagrande, $OCR$, $C_c$, $C_r$, $C_v$ y calculadora de asentamiento 1D Terzaghi ($\Delta H, t_{90}$).
- **Formatos Corporativos Seleccionables (PDF y Excel `.xlsx`)**:
  - **Informe Corporativo Acreditado ISO/IEC 17025** (Carta de Entrega opcional + hojas separadas por ensayo + gráficas 240 DPI + condiciones ambientales `T °C / %HR` + registro fotográfico de probetas + 4 firmas de aprobación).
  - **Formato SGI Consultoría INVIAS / Pavimentos** (encabezado SGI, tabla de equipos calibrados, panel normativo, fotos y firmas).
  - **Resumen Ejecutivo Benchline** + libro Excel formulado de 5 hojas con logos, gráficas, fotografías y fórmulas vivas (`SLOPE`, `INTERCEPT`, `LOG10`).
- **Órdenes de Ensayo e Interoperabilidad**: creación y exportación a PDF/Excel (`COUNTIF`), importación directa de archivos **`.georder.json`** desde **Benchline Logs** y exportación de **Material JSON** para **Benchline Slope**.

---

## Licencia

Distribuido bajo licencia **MIT** ([LICENSE](LICENSE)).
